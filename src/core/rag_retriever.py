# -*- coding: utf-8 -*-
"""
Module RAG de Schéma & Few-Shot Dynamique (IA Générative & IA Textuelle).
Permet de sélectionner uniquement les tables pertinentes d'un grand schéma SGBD
et d'injecter les exemples Few-Shot les plus proches de la question métier.

Supporte deux modes de vectorisation :
1. Embeddings denses via Ollama (/api/embeddings) si activé et disponible.
2. Vectorisation hybride TF-IDF (unigrammes + bigrammes + normalisation FR/EN)
   avec similarité cosinus en Python pur (0 dépendance externe, 100% hors-ligne).
"""

import json
import math
import os
import re
import unicodedata
from collections import Counter
from typing import Dict, Any, List, Optional, Tuple


FR_EN_STOPWORDS = {
    "le", "la", "les", "un", "une", "des", "du", "de", "d", "l", "et", "ou",
    "a", "au", "aux", "en", "dans", "par", "pour", "sur", "avec", "sans",
    "ce", "cet", "cette", "ces", "mon", "ma", "mes", "qui", "que", "quoi",
    "quel", "quels", "quelle", "quelles", "est", "sont", "donne", "moi",
    "affiche", "liste", "trouve", "montre", "plus", "moins", "tous", "toutes",
    "the", "a", "an", "of", "to", "in", "for", "on", "with", "by", "from",
    "is", "are", "show", "give", "me", "list", "get", "all", "where",
}

# Synonymes métier FR <-> EN pour améliorer le rappel sémantique sur les schémas SQL
DOMAIN_SYNONYMS: Dict[str, List[str]] = {
    "client": ["user", "users", "customer", "customers", "acheteur"],
    "clients": ["user", "users", "customer", "customers", "acheteur"],
    "utilisateur": ["user", "users", "client", "customer"],
    "utilisateurs": ["user", "users", "client", "customer"],
    "commande": ["order", "orders", "achat", "transaction", "transactions"],
    "commandes": ["order", "orders", "achat", "transaction", "transactions"],
    "chiffre": ["amount", "montant", "revenue", "price", "total", "orders", "transactions"],
    "affaires": ["amount", "montant", "revenue", "price", "total", "orders"],
    "ca": ["amount", "montant", "revenue", "orders", "transactions"],
    "produit": ["product", "products", "item", "items", "article", "stock"],
    "produits": ["product", "products", "item", "items", "article", "stock"],
    "stock": ["stock_qty", "inventory", "products", "quantity"],
    "prix": ["price", "unit_price", "amount", "montant"],
    "montant": ["amount", "price", "total", "orders", "transactions"],
    "pays": ["country", "pays", "region"],
    "email": ["email", "mail", "courriel", "users", "customers"],
    "inactif": ["is_active", "active", "inactive", "users"],
    "inactifs": ["is_active", "active", "inactive", "users"],
    "attente": ["pending", "status", "statut", "orders"],
    "facture": ["invoice", "invoices", "order", "orders", "payment"],
    "paiement": ["payment", "payments", "paid", "status", "transactions"],
    "coupon": ["voucher", "vouchers", "promo", "discount"],
    "categorie": ["category", "categories", "category_id", "products"],
}

DEFAULT_FEW_SHOT_EXAMPLES: List[Dict[str, Any]] = [
    {
        "question": "Quels sont les clients inactifs sans commande ?",
        "tables": ["users", "orders"],
        "sql": (
            "SELECT u.id, u.email, u.full_name\n"
            "FROM users u\n"
            "LEFT JOIN orders o ON o.user_id = u.id\n"
            "WHERE o.id IS NULL\n"
            "LIMIT 50;"
        ),
    },
    {
        "question": "Donne-moi les meilleurs clients par chiffre d'affaires",
        "tables": ["users", "orders"],
        "sql": (
            "SELECT u.id, u.full_name, SUM(o.amount) AS total_chiffre_affaires\n"
            "FROM users u\n"
            "JOIN orders o ON o.user_id = u.id\n"
            "WHERE o.status = 'PAID'\n"
            "GROUP BY u.id, u.full_name\n"
            "ORDER BY total_chiffre_affaires DESC\n"
            "LIMIT 10;"
        ),
    },
    {
        "question": "Liste les commandes en attente les plus récentes",
        "tables": ["orders"],
        "sql": (
            "SELECT id, user_id, amount, status, created_at\n"
            "FROM orders\n"
            "WHERE status = 'PENDING'\n"
            "ORDER BY created_at DESC\n"
            "LIMIT 50;"
        ),
    },
    {
        "question": "Quels produits ont un stock faible ?",
        "tables": ["products"],
        "sql": (
            "SELECT id, name, price, stock_qty\n"
            "FROM products\n"
            "WHERE stock_qty < 10\n"
            "ORDER BY stock_qty ASC\n"
            "LIMIT 50;"
        ),
    },
    {
        "question": "Montant moyen des transactions payées par pays",
        "tables": ["transactions"],
        "sql": (
            "SELECT pays, AVG(montant) AS montant_moyen, COUNT(*) AS nb_transactions\n"
            "FROM transactions\n"
            "WHERE statut = 'PAID'\n"
            "GROUP BY pays\n"
            "ORDER BY montant_moyen DESC\n"
            "LIMIT 20;"
        ),
    },
]


def _normalize_text(text: str) -> str:
    """Supprime les accents, passe en minuscules et remplace les underscores par des espaces."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    without_accents = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return without_accents.replace("_", " ")


def _tokenize_with_ngrams(text: str, expand_synonyms: bool = False) -> List[str]:
    """Extrait les unigrammes normalisés, bigrammes et synonymes métier éventuels."""
    cleaned = _normalize_text(text)
    raw_tokens = re.findall(r"[a-z0-9]+", cleaned)
    tokens = [t for t in raw_tokens if len(t) > 1 and t not in FR_EN_STOPWORDS]

    features = list(tokens)
    # Bigrammes pour capturer des expressions composées (ex: "chiffre affaires", "stock qty")
    for i in range(len(tokens) - 1):
        features.append(f"{tokens[i]}_{tokens[i + 1]}")

    if expand_synonyms:
        expanded: List[str] = []
        for t in tokens:
            if t in DOMAIN_SYNONYMS:
                expanded.extend(DOMAIN_SYNONYMS[t])
        features.extend(expanded)

    return features


class SchemaRAGRetriever:
    """
    Moteur RAG léger pour l'indexation de schémas relationnels et d'exemples Few-Shot.
    """

    def __init__(
        self,
        schema: Dict[str, List[str]],
        table_descriptions: Optional[Dict[str, str]] = None,
        few_shot_examples: Optional[List[Dict[str, Any]]] = None,
        use_ollama_embeddings: bool = False,
        embedding_model: Optional[str] = None,
        ollama_base_url: Optional[str] = None,
    ):
        self.schema = schema
        self.table_descriptions = table_descriptions or {}
        self.few_shot_examples = list(few_shot_examples or DEFAULT_FEW_SHOT_EXAMPLES)
        self.use_ollama_embeddings = use_ollama_embeddings
        self.embedding_model = embedding_model or os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
        self.ollama_base_url = (
            ollama_base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        ).rstrip("/")

        self._table_docs: Dict[str, str] = {}
        self._table_tokens: Dict[str, List[str]] = {}
        self._idf: Dict[str, float] = {}
        self._table_vectors: Dict[str, Dict[str, float]] = {}
        self._dense_vectors: Dict[str, List[float]] = {}
        self.embedding_backend: str = "tfidf_cosine"

        self.rebuild_index()

    def update_schema(
        self,
        schema: Dict[str, List[str]],
        table_descriptions: Optional[Dict[str, str]] = None,
    ) -> None:
        """Met à jour le schéma et reconstruit l'index vectoriel."""
        self.schema = schema
        if table_descriptions is not None:
            self.table_descriptions = table_descriptions
        self.rebuild_index()

    def add_few_shot_example(self, question: str, sql: str, tables: List[str]) -> None:
        """Ajoute un exemple Few-Shot validé à la base de connaissances."""
        self.few_shot_examples.append(
            {"question": question, "sql": sql, "tables": [t.lower() for t in tables]}
        )

    def _get_ollama_embedding(self, text: str) -> Optional[List[float]]:
        """Interroge Ollama /api/embeddings si activé ; retourne None en cas d'indisponibilité."""
        if not self.use_ollama_embeddings:
            return None
        try:
            import urllib.request

            payload = {"model": self.embedding_model, "prompt": text}
            req = urllib.request.Request(
                f"{self.ollama_base_url}/api/embeddings",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                emb = data.get("embedding")
                if isinstance(emb, list) and len(emb) > 0:
                    return emb
        except Exception:
            return None
        return None

    def rebuild_index(self) -> None:
        """Construit les représentations vectorielles des tables du schéma."""
        self._table_docs = {}
        self._table_tokens = {}
        self._dense_vectors = {}

        for table, cols in self.schema.items():
            desc = self.table_descriptions.get(table, "")
            doc = f"table {table} colonnes {' '.join(cols)} {desc}".strip()
            self._table_docs[table] = doc
            self._table_tokens[table] = _tokenize_with_ngrams(doc, expand_synonyms=False)

        # Tentative d'embeddings denses Ollama si explicitement demandé
        if self.use_ollama_embeddings:
            dense_ok = True
            for table, doc in self._table_docs.items():
                vec = self._get_ollama_embedding(doc)
                if vec is None:
                    dense_ok = False
                    break
                self._dense_vectors[table] = vec
            if dense_ok and self._dense_vectors:
                self.embedding_backend = f"ollama:{self.embedding_model}"
                return

        # Calcul IDF lissé (sublinear TF-IDF)
        self.embedding_backend = "tfidf_cosine"
        n_docs = max(len(self._table_tokens), 1)
        doc_freq: Counter = Counter()
        for tokens in self._table_tokens.values():
            for term in set(tokens):
                doc_freq[term] += 1

        self._idf = {
            term: math.log((1 + n_docs) / (1 + df)) + 1.0
            for term, df in doc_freq.items()
        }
        self._table_vectors = {
            table: self._to_tfidf_vector(tokens)
            for table, tokens in self._table_tokens.items()
        }

    def _to_tfidf_vector(self, tokens: List[str]) -> Dict[str, float]:
        counts = Counter(tokens)
        vec: Dict[str, float] = {}
        for term, tf in counts.items():
            idf = self._idf.get(term, 1.0)
            vec[term] = (1.0 + math.log(tf)) * idf
        return vec

    @staticmethod
    def _cosine_sparse(v1: Dict[str, float], v2: Dict[str, float]) -> float:
        if not v1 or not v2:
            return 0.0
        dot = sum(val * v2.get(k, 0.0) for k, val in v1.items())
        norm1 = math.sqrt(sum(val * val for val in v1.values()))
        norm2 = math.sqrt(sum(val * val for val in v2.values()))
        if norm1 == 0.0 or norm2 == 0.0:
            return 0.0
        return dot / (norm1 * norm2)

    @staticmethod
    def _cosine_dense(v1: List[float], v2: List[float]) -> float:
        dot = sum(a * b for a, b in zip(v1, v2))
        norm1 = math.sqrt(sum(a * a for a in v1))
        norm2 = math.sqrt(sum(b * b for b in v2))
        if norm1 == 0.0 or norm2 == 0.0:
            return 0.0
        return dot / (norm1 * norm2)

    def _expand_foreign_key_neighbors(self, selected: List[str]) -> List[str]:
        """Ajoute les tables liées par clé étrangère implicite (ex: user_id -> users) si présentes."""
        expanded = list(selected)
        all_tables_lower = {t.lower(): t for t in self.schema}
        for tbl in list(selected):
            for col in self.schema.get(tbl, []):
                col_l = col.lower()
                if col_l.endswith("_id"):
                    stem = col_l[:-3]
                    for candidate in (stem, f"{stem}s", f"{stem}es"):
                        if candidate in all_tables_lower:
                            real_tbl = all_tables_lower[candidate]
                            if real_tbl not in expanded:
                                expanded.append(real_tbl)
        return expanded

    def retrieve_schema(
        self,
        query: str,
        top_k: int = 4,
        include_fk_neighbors: bool = True,
    ) -> Tuple[Dict[str, List[str]], List[Dict[str, Any]]]:
        """
        Sélectionne les top-k tables du schéma les plus pertinentes pour la question métier.
        Retourne (sous_schema_filtre, details_scores).
        """
        if not self.schema:
            return {}, []

        # Si le schéma est déjà très petit (<= top_k), on calcule quand même les scores pour la transparence
        scored: List[Tuple[str, float]] = []

        if self.embedding_backend.startswith("ollama:") and self._dense_vectors:
            q_vec = self._get_ollama_embedding(query)
            if q_vec is not None:
                for table, t_vec in self._dense_vectors.items():
                    scored.append((table, self._cosine_dense(q_vec, t_vec)))
            else:
                # Repli silencieux si Ollama tombe pendant l'exécution
                q_tokens = _tokenize_with_ngrams(query, expand_synonyms=True)
                q_sparse = self._to_tfidf_vector(q_tokens)
                for table, t_vec in self._table_vectors.items():
                    scored.append((table, self._cosine_sparse(q_sparse, t_vec)))
        else:
            q_tokens = _tokenize_with_ngrams(query, expand_synonyms=True)
            q_sparse = self._to_tfidf_vector(q_tokens)
            for table, t_vec in self._table_vectors.items():
                scored.append((table, self._cosine_sparse(q_sparse, t_vec)))

        scored.sort(key=lambda item: (-item[1], item[0]))
        top_tables = [tbl for tbl, _ in scored[: max(1, top_k)]]

        if include_fk_neighbors and len(self.schema) > top_k:
            top_tables = self._expand_foreign_key_neighbors(top_tables)

        filtered_schema = {tbl: self.schema[tbl] for tbl in top_tables if tbl in self.schema}
        score_map = dict(scored)
        details = [
            {
                "table": tbl,
                "score": round(score_map.get(tbl, 0.0), 4),
                "columns_count": len(self.schema[tbl]),
            }
            for tbl in top_tables
            if tbl in self.schema
        ]
        return filtered_schema, details

    def retrieve_few_shots(
        self,
        query: str,
        top_k: int = 2,
        allowed_tables: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Récupère les exemples Few-Shot les plus similaires et compatibles avec le schéma actif.
        """
        allowed_set = {t.lower() for t in (allowed_tables or self.schema.keys())}
        q_tokens = _tokenize_with_ngrams(query, expand_synonyms=True)
        q_vec = Counter(q_tokens)
        q_float = {k: float(v) for k, v in q_vec.items()}

        scored_examples: List[Tuple[float, Dict[str, Any]]] = []
        for ex in self.few_shot_examples:
            ex_tables = {t.lower() for t in ex.get("tables", [])}
            if ex_tables and not ex_tables.issubset(allowed_set):
                continue
            ex_tokens = _tokenize_with_ngrams(ex["question"], expand_synonyms=True)
            ex_vec = {k: float(v) for k, v in Counter(ex_tokens).items()}
            sim = self._cosine_sparse(q_float, ex_vec)
            if sim > 0.0:
                scored_examples.append((sim, ex))

        scored_examples.sort(key=lambda item: -item[0])
        return [
            {
                "question": ex["question"],
                "sql": ex["sql"],
                "similarity": round(sim, 4),
            }
            for sim, ex in scored_examples[:top_k]
        ]

