# -*- coding: utf-8 -*-
"""
Moteur de Génération Text-to-SQL Agentique & Sécurisé (Partie 5 + Amélioration IA Générative/NLP).
Intègre :
1. RAG de schéma & Few-Shot dynamique (SchemaRAGRetriever : TF-IDF cosinus / Ollama embeddings).
2. Sorties structurées Pydantic v2 (StructuredSQLResponse).
3. Validation AST complète via sqlglot (SQLASTGuard : tables + colonnes + lecture seule + CTE).
4. Boucle agentique d'auto-correction (Reflexion / Retry) en cas d'erreur de validation AST.
"""

import re
import time
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from .llm_client import LLMClient
from .rag_retriever import SchemaRAGRetriever
from .sql_ast_guard import SQLASTGuard


class StructuredSQLResponse(BaseModel):
    """Contrat de sortie structurée retourné par le LLM pour la génération Text-to-SQL."""

    sql: str = Field(..., min_length=1, description="Requête SQL SELECT exécutable et sécurisée.")
    explanation: str = Field(
        default="",
        description="Brève explication métier en français de la requête générée.",
    )
    confidence: float = Field(
        default=0.85,
        ge=0.0,
        le=1.0,
        description="Score de confiance estimé entre 0 et 1.",
    )


class TextToSQLGenerator:
    """Traduit les questions métier en SQL sécurisé via RAG, AST sqlglot et auto-correction."""

    SYSTEM_PROMPT_TEMPLATE = """Tu es un expert SQL DBA d'élite.
Ton objectif est de convertir la question métier de l'utilisateur en une requête SQL SELECT optimisée et sécurisée.

RÈGLES ABSOLUES ET IMPÉRATIVES :
1. Tu ne dois utiliser QUE les tables et colonnes explicitement déclarées dans le schéma ci-dessous.
   Toute référence à une table ou colonne absente du schéma est STRICTEMENT INTERDITE (Zéro Hallucination).
2. Seules les requêtes de lecture (SELECT ou WITH ... SELECT) sont autorisées. JAMAIS de DROP, ALTER, DELETE, UPDATE ou INSERT.
3. Inclus TOUJOURS une clause LIMIT (maximum 100 par défaut si non spécifié).
4. Respecte le dialecte SQL cible : {dialect}.
5. Réponds au format JSON strict avec les clés : "sql", "explanation", "confidence".

SCHÉMA PERTINENT SÉLECTIONNÉ PAR RAG :
{schema_summary}
{few_shot_block}"""

    CORRECTION_PROMPT_TEMPLATE = """Ta tentative SQL précédente a échoué à la validation AST de sécurité.

Question métier d'origine :
{original_question}

Requête SQL rejetée :
{rejected_sql}

Erreurs détectées par le Schema Guard (AST sqlglot) :
{errors_list}

Corrige la requête SQL en utilisant STRICTEMENT les tables et colonnes du schéma fourni, en lecture seule (SELECT) avec LIMIT.
Réponds au format JSON strict avec les clés : "sql", "explanation", "confidence"."""

    def __init__(
        self,
        schema_context: Optional[Dict[str, List[str]]] = None,
        llm_client: Optional[LLMClient] = None,
        table_descriptions: Optional[Dict[str, str]] = None,
        use_ollama_embeddings: bool = False,
        audit_logger: Optional[Any] = None,
    ):
        self.schema = schema_context or {
            "users": ["id", "email", "full_name", "created_at", "is_active", "country"],
            "orders": ["id", "user_id", "amount", "status", "created_at"],
            "order_items": ["id", "order_id", "product_id", "quantity", "unit_price"],
            "products": ["id", "name", "category_id", "price", "stock_qty"],
        }
        self.llm = llm_client or LLMClient()
        self.audit_logger = audit_logger
        self.retriever = SchemaRAGRetriever(
            schema=self.schema,
            table_descriptions=table_descriptions,
            use_ollama_embeddings=use_ollama_embeddings,
        )

    def set_schema(
        self,
        schema: Dict[str, List[str]],
        table_descriptions: Optional[Dict[str, str]] = None,
    ) -> None:
        """Met à jour le schéma de référence et reconstruit l'index RAG."""
        self.schema = schema
        self.retriever.update_schema(schema, table_descriptions=table_descriptions)

    def _get_schema_summary(self, schema_subset: Optional[Dict[str, List[str]]] = None) -> str:
        target = schema_subset if schema_subset is not None else self.schema
        lines = []
        for table, cols in sorted(target.items()):
            lines.append(f"- Table '{table}' : colonnes [{', '.join(cols)}]")
        return "\n".join(lines)

    @staticmethod
    def _format_few_shots(examples: List[Dict[str, Any]]) -> str:
        if not examples:
            return ""
        blocks = ["\nEXEMPLES FEW-SHOT PERTINENTS :"]
        for idx, ex in enumerate(examples, start=1):
            blocks.append(f"Exemple {idx} — Question : {ex['question']}\nSQL :\n{ex['sql']}")
        return "\n\n".join(blocks) + "\n"

    def generate_sql(
        self,
        natural_language_prompt: str,
        dialect: str = "postgresql",
        max_retries: int = 2,
        use_rag: bool = True,
        top_k_tables: int = 4,
    ) -> Dict[str, Any]:
        """
        Génère une requête SQL sécurisée via :
        1. Filtrage anti-injection dans le prompt.
        2. RAG de schéma (top-k tables) + Few-Shot dynamique.
        3. Sortie structurée Pydantic + Validation AST sqlglot.
        4. Boucle d'auto-correction (Reflexion) jusqu'à max_retries tentatives.
        """
        start_t = time.perf_counter()

        # 1. Vérification contre les injections directes dans le prompt
        p_lower = natural_language_prompt.lower()
        if any(w in p_lower for w in ["drop table", "supprime la base", "delete from", "truncate"]):
            latency_ms = (time.perf_counter() - start_t) * 1000.0
            self._record_llm_trace(
                latency_ms=latency_ms,
                prompt_chars=len(natural_language_prompt),
                response_chars=0,
                attempts=0,
                self_corrected=False,
                status="BLOCKED",
                confidence=1.0,
                error_summary="Prompt injection / action destructive bloquée",
            )
            return {
                "status": "BLOCKED",
                "message": "Tentative de génération d'action destructive bloquée par la politique de sécurité.",
                "generated_sql": None,
                "latency_ms": round(latency_ms, 2),
            }

        # 2. RAG de schéma & Few-Shot dynamique
        if use_rag:
            retrieved_schema, rag_scores = self.retriever.retrieve_schema(
                natural_language_prompt, top_k=top_k_tables
            )
            few_shots = self.retriever.retrieve_few_shots(
                natural_language_prompt,
                top_k=2,
                allowed_tables=list(self.schema.keys()),
            )
        else:
            retrieved_schema = self.schema
            rag_scores = [
                {"table": t, "score": 1.0, "columns_count": len(cols)}
                for t, cols in self.schema.items()
            ]
            few_shots = []

        schema_summary = self._get_schema_summary(retrieved_schema)
        few_shot_block = self._format_few_shots(few_shots)
        system_prompt = self.SYSTEM_PROMPT_TEMPLATE.format(
            dialect=dialect,
            schema_summary=schema_summary,
            few_shot_block=few_shot_block,
        )

        # 3. Boucle agentique : Génération structurée -> Validation AST -> Auto-correction
        current_prompt = natural_language_prompt
        attempts_history: List[Dict[str, Any]] = []
        last_sql = ""
        last_explanation = ""
        last_confidence = 0.0
        safety_report: Dict[str, Any] = {"is_safe": False, "errors": [], "referenced_tables": []}

        total_attempts = max(1, max_retries + 1)
        for attempt in range(1, total_attempts + 1):
            structured = self.llm.complete_structured(
                system_prompt=system_prompt,
                user_prompt=current_prompt,
                response_model=StructuredSQLResponse,
                temperature=0.0,
            )
            clean_sql = self._clean_sql_output(structured.sql)
            last_sql = clean_sql
            last_explanation = structured.explanation
            last_confidence = structured.confidence

            safety_report = self._validate_sql(clean_sql, dialect=dialect)
            attempts_history.append(
                {
                    "attempt": attempt,
                    "sql": clean_sql,
                    "is_safe": safety_report["is_safe"],
                    "errors": safety_report["errors"],
                }
            )

            if safety_report["is_safe"]:
                break

            # Préparation du prompt de correction (Reflexion) pour la tentative suivante
            if attempt < total_attempts:
                errors_bullet = "\n".join(f"- {err}" for err in safety_report["errors"])
                current_prompt = self.CORRECTION_PROMPT_TEMPLATE.format(
                    original_question=natural_language_prompt,
                    rejected_sql=clean_sql,
                    errors_list=errors_bullet,
                )

        latency_ms = (time.perf_counter() - start_t) * 1000.0

        if not safety_report["is_safe"]:
            self._record_llm_trace(
                latency_ms=latency_ms,
                prompt_chars=len(system_prompt) + len(natural_language_prompt),
                response_chars=len(last_sql),
                attempts=len(attempts_history),
                self_corrected=False,
                status="VALIDATION_FAILED",
                confidence=last_confidence,
                error_summary="; ".join(safety_report["errors"])[:300],
            )
            return {
                "status": "VALIDATION_FAILED",
                "message": "La requête générée n'a pas passé la validation AST de sécurité après auto-correction.",
                "errors": safety_report["errors"],
                "generated_sql": last_sql,
                "attempts": len(attempts_history),
                "self_corrected": False,
                "latency_ms": round(latency_ms, 2),
                "attempts_history": attempts_history,
            }

        # 4. Ajout automatique d'une clause LIMIT si absente
        final_sql = self._ensure_limit(last_sql)
        self._record_llm_trace(
            latency_ms=latency_ms,
            prompt_chars=len(system_prompt) + len(natural_language_prompt),
            response_chars=len(final_sql),
            attempts=len(attempts_history),
            self_corrected=len(attempts_history) > 1,
            status="SUCCESS",
            confidence=last_confidence,
        )

        return {
            "status": "SUCCESS",
            "prompt": natural_language_prompt,
            "generated_sql": final_sql,
            "explanation": last_explanation,
            "confidence": last_confidence,
            "dialect": dialect,
            "provider": self.llm.provider,
            "model_name": self.llm.model_name or self.llm.provider,
            "latency_ms": round(latency_ms, 2),
            "tables_involved": safety_report["referenced_tables"],
            "columns_involved": safety_report.get("referenced_columns", []),
            "attempts": len(attempts_history),
            "self_corrected": len(attempts_history) > 1,
            "rag_context": {
                "embedding_backend": self.retriever.embedding_backend,
                "selected_tables": rag_scores,
                "few_shots_used": len(few_shots),
            },
            "safety_checks": {
                "is_read_only": True,
                "has_limit_guard": True,
                "schema_aligned": True,
                "ast_validated": safety_report.get("ast_valid", True),
            },
        }

    def _record_llm_trace(
        self,
        latency_ms: float,
        prompt_chars: int,
        response_chars: int,
        attempts: int,
        self_corrected: bool,
        status: str,
        confidence: Optional[float] = None,
        error_summary: Optional[str] = None,
    ) -> None:
        """Enregistre la trace d'observabilité si un AuditLogger est connecté."""
        if self.audit_logger is not None and hasattr(self.audit_logger, "log_llm_trace"):
            self.audit_logger.log_llm_trace(
                task_type="text2sql",
                provider=self.llm.provider,
                model_name=self.llm.model_name or self.llm.provider,
                latency_ms=latency_ms,
                prompt_chars=prompt_chars,
                response_chars=response_chars,
                attempts=attempts,
                self_corrected=self_corrected,
                status=status,
                confidence=confidence,
                error_summary=error_summary,
            )

    def _clean_sql_output(self, raw_text: str) -> str:
        """Nettoie le texte en retirant les backticks ```sql et espaces superflus."""
        text = re.sub(r"^```(?:sql)?\s*", "", raw_text.strip(), flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text).strip()
        return text

    def _validate_sql(self, sql: str, dialect: str = "postgresql") -> Dict[str, Any]:
        """Valide la requête SQL via l'AST sqlglot (lecture seule + tables & colonnes du schéma)."""
        return SQLASTGuard.validate(sql=sql, schema=self.schema, dialect=dialect)

    def _ensure_limit(self, sql: str, default_limit: int = 50) -> str:
        """Garantit la présence d'une clause LIMIT pour éviter d'inonder la mémoire."""
        if not re.search(r"\bLIMIT\s+\d+", sql, re.IGNORECASE):
            sql = sql.rstrip(";") + f"\nLIMIT {default_limit};"
        return sql
