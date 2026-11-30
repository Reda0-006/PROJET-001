# -*- coding: utf-8 -*-
"""
Module de Recommandation d'Indexation (Index Advisor)
Règles d'ordre des clés composites, index couvrants et génération DDL non-bloquante.
"""

from typing import Dict, Any, List, Optional
import re
from .index_hygiene import IndexHygieneAnalyzer

class IndexAdvisor:
    """Conseiller d'indexation intelligent : analyse les filtres et génère les DDLs non-bloquants."""

    @classmethod
    def recommend_index(
        cls,
        table_name: str,
        where_clause: str = "",
        order_by_clause: str = "",
        select_columns: List[str] = None,
        dialect: str = "postgresql",
        existing_indexes: List[str] = None
    ) -> Dict[str, Any]:
        """
        Détermine la clé d'index optimale selon la règle :
        [Égalités stricte] -> [Inégalités / Plages] -> [Tris ORDER BY]
        """
        select_columns = select_columns or []
        existing_indexes = existing_indexes or []

        equality_cols = []
        range_cols = []

        # Extraction des prédicats d'égalité : col = val
        eq_matches = re.findall(r"\b([a-zA-Z_]\w*)\s*=\s*(?::val|\'|\d)", where_clause)
        for col in eq_matches:
            c = col.lower().strip()
            if c not in equality_cols and c not in ["null"]:
                equality_cols.append(c)

        # Extraction des prédicats de plage : col >, <, >=, <=, BETWEEN
        range_matches = re.findall(r"\b([a-zA-Z_]\w*)\s*(?:>=|<=|>|<|\bBETWEEN\b)", where_clause, re.IGNORECASE)
        for col in range_matches:
            c = col.lower().strip()
            if c not in equality_cols and c not in range_cols:
                range_cols.append(c)

        # Extraction des colonnes de tri
        order_cols = []
        if order_by_clause:
            raw_order = re.findall(r"\b([a-zA-Z_]\w*)\b(?:\s+(?:ASC|DESC))?", order_by_clause, re.IGNORECASE)
            for c in raw_order:
                col_clean = c.lower().strip()
                if col_clean not in ["asc", "desc"] and col_clean not in equality_cols and col_clean not in order_cols:
                    order_cols.append(col_clean)

        # Ordre composite optimal
        optimal_keys = equality_cols + range_cols + order_cols

        if not optimal_keys:
            return {
                "has_recommendation": False,
                "message": "Aucune colonne candidate identifiée dans les clauses WHERE / ORDER BY."
            }

        # Détection d'index couvrant (Include / Covering)
        covering_cols = [c.lower() for c in select_columns if c.lower() not in optimal_keys and c != "*"]

        # Génération du nom de l'index
        idx_name = f"idx_{table_name}_{'_'.join(optimal_keys[:3])}"

        # Vérification stricte selon la règle du préfixe gauche B-Tree
        coverage = IndexHygieneAnalyzer.is_covered_by_existing(
            table_name=table_name,
            candidate_columns=optimal_keys,
            existing_indexes=existing_indexes,
            candidate_name=idx_name,
        )
        already_indexed = coverage["is_covered"]

        # Génération du DDL non bloquant
        if dialect.lower() == "postgresql":
            include_clause = f" INCLUDE ({', '.join(covering_cols)})" if covering_cols and len(covering_cols) <= 4 else ""
            ddl = f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {idx_name} ON {table_name} ({', '.join(optimal_keys)}){include_clause};"
        elif dialect.lower() in ["mysql", "mariadb"]:
            ddl = f"ALTER TABLE {table_name} ADD INDEX {idx_name} ({', '.join(optimal_keys)}), ALGORITHM=INPLACE, LOCK=NONE;"
        else:
            ddl = f"CREATE INDEX {idx_name} ON {table_name} ({', '.join(optimal_keys)});"

        # Génération des snippets pour ORMs populaires (Django, SQLAlchemy, Prisma)
        cls_name = table_name.capitalize()
        orm_templates = {
            "django": f"migrations.AddIndex(\n    model_name='{table_name.lower()}',\n    index=models.Index(\n        fields={optimal_keys},\n        name='{idx_name}'\n    )\n)",
            "sqlalchemy": f"Index('{idx_name}', {', '.join([f'{cls_name}.{c}' for c in optimal_keys])})",
            "prisma": f"@@index([{', '.join(optimal_keys)}], name: \"{idx_name}\")"
        }

        return {
            "has_recommendation": True,
            "table": table_name,
            "index_name": idx_name,
            "ordered_columns": optimal_keys,
            "equality_columns": equality_cols,
            "range_columns": range_cols,
            "order_columns": order_cols,
            "covering_columns": covering_cols,
            "already_indexed": already_indexed,
            "covering_existing_index": coverage.get("covering_index"),
            "ddl": ddl,
            "orm_templates": orm_templates,
            "safety_note": "DDL non-bloquant adapté à l'exécution en environnement de production."
        }

