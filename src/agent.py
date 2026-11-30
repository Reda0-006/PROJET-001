# -*- coding: utf-8 -*-
"""
Agent Central d'Optimisation et d'Assistance DBA (DBA Agent)
Orchestre la sanitisation, l'analyse de plan EXPLAIN, l'indexation, le Text-to-SQL et la vulgarisation LLM.
"""

from typing import Dict, Any, List, Optional
import re
from .core.sanitizer import SQLSanitizer
from .core.analyzer import ExplainAnalyzer
from .core.advisor import IndexAdvisor
from .core.text2sql import TextToSQLGenerator
from .core.llm_client import LLMClient
from .core.slow_log import SlowQueryLogParser
from .simulator.hypopg_simulator import HypoPGSimulator

class DBAgent:
    """Agent autonome d'assistance DBA pour les développeurs et administrateurs."""

    def __init__(
        self,
        dialect: str = "postgresql",
        schema_context: Optional[Dict[str, List[str]]] = None,
        llm_client: Optional[LLMClient] = None
    ):
        self.dialect = dialect
        self.llm = llm_client or LLMClient()
        self.text2sql = TextToSQLGenerator(schema_context=schema_context, llm_client=self.llm)

    def set_schema(self, schema: Dict[str, List[str]]) -> None:
        """Actualise le schéma de la base de données."""
        self.text2sql.set_schema(schema)

    def analyze_query(self, raw_sql: str, explain_plan: Optional[Any] = None) -> Dict[str, Any]:
        """
        Cycle complet d'audit d'une requête SQL :
        1. Contrôle de sécurité (blocage des commandes destructives).
        2. Masquage PII (anonymisation des valeurs scalaires).
        3. Analyse du plan EXPLAIN et vulgarisation.
        4. Recommandation d'indexation composite & DDL non-bloquant.
        """
        # Étape 1 : Contrôle de sécurité
        is_safe, safety_warnings = SQLSanitizer.check_safety(raw_sql)
        if not is_safe:
            return {
                "status": "BLOCKED",
                "message": "Requête bloquée par la politique de sécurité de l'Agent.",
                "reasons": safety_warnings
            }

        # Étape 2 : Masquage des données sensibles
        sanitized_sql, params, fingerprint = SQLSanitizer.sanitize(raw_sql)

        # Étape 3 : Analyse du plan d'exécution
        explain_diagnosis = None
        human_explanation = None
        if explain_plan:
            explain_diagnosis = ExplainAnalyzer.analyze_plan(explain_plan, sanitized_sql)
            # Génération de l'explication vulgarisée par le LLM
            human_explanation = self._explain_in_natural_language(explain_diagnosis)

        # Étape 4 : Extraction des éléments pour recommandation d'index
        from_match = re.search(r"\bFROM\s+([a-zA-Z_]\w*)", sanitized_sql, re.IGNORECASE)
        table_name = from_match.group(1) if from_match else "target_table"

        where_match = re.search(r"\bWHERE\s+(.*?)(?:\bORDER\s+BY\b|\bGROUP\s+BY\b|\bLIMIT\b|;|$)", sanitized_sql, re.IGNORECASE | re.DOTALL)
        where_clause = where_match.group(1).strip() if where_match else ""

        order_match = re.search(r"\bORDER\s+BY\s+(.*?)(?:\bLIMIT\b|;|$)", sanitized_sql, re.IGNORECASE | re.DOTALL)
        order_clause = order_match.group(1).strip() if order_match else ""

        select_match = re.search(r"\bSELECT\s+(.*?)\bFROM\b", sanitized_sql, re.IGNORECASE | re.DOTALL)
        select_cols = [c.strip() for c in select_match.group(1).split(",")] if select_match else []

        index_recommendation = None
        if where_clause or order_clause:
            index_recommendation = IndexAdvisor.recommend_index(
                table_name=table_name,
                where_clause=where_clause,
                order_by_clause=order_clause,
                select_columns=select_cols,
                dialect=self.dialect
            )
            
            # Enrichissement avec la simulation virtuelle What-If (Partie 6)
            if index_recommendation and index_recommendation.get("has_recommendation"):
                current_cost = explain_diagnosis.get("total_estimated_cost", 10000.0) if explain_diagnosis else 10000.0
                est_rows = 100000  # Valeur par défaut
                if explain_plan:
                    if isinstance(explain_plan, dict):
                        est_rows = explain_plan.get("Actual Rows", explain_plan.get("Plan Rows", 100000))
                    elif isinstance(explain_plan, list) and len(explain_plan) > 0:
                        plan_root = explain_plan[0].get("Plan", explain_plan[0])
                        est_rows = plan_root.get("Actual Rows", plan_root.get("Plan Rows", 100000))

                sim_diff = HypoPGSimulator.simulate_cost_differential(
                    current_cost=current_cost,
                    table_rows=est_rows,
                    has_equality=len(index_recommendation.get("equality_columns", [])) > 0
                )
                est_size = HypoPGSimulator.estimate_index_size(table_rows=est_rows)
                index_recommendation["simulation"] = sim_diff
                index_recommendation["estimated_size"] = est_size

        return {
            "status": "SUCCESS",
            "fingerprint": fingerprint,
            "sanitized_sql": sanitized_sql,
            "extracted_parameters_count": len(params),
            "explain_diagnosis": explain_diagnosis,
            "human_explanation": human_explanation,
            "index_recommendation": index_recommendation
        }

    def ask(self, natural_language_question: str) -> Dict[str, Any]:
        """Convertit une question métier en requête SQL sécurisée et ancrée au schéma."""
        return self.text2sql.generate_sql(natural_language_question, dialect=self.dialect)

    def analyze_slow_query_log(self, log_content: str, max_queries: int = 5) -> Dict[str, Any]:
        """
        Ingère un journal de requêtes lentes (PostgreSQL ou MySQL), extrait les plus coûteuses
        et exécute un audit complet avec recommandation d'indexation pour chacune.
        """
        entries = SlowQueryLogParser.parse_log_content(log_content)
        analyzed_queries = []

        for entry in entries[:max_queries]:
            sql = entry["sql"]
            duration = entry["duration_ms"]
            simulated_cost = max(1000.0, duration * 10.0)
            fake_explain = {
                "Node Type": "Seq Scan",
                "Total Cost": simulated_cost,
                "Plan Rows": int(duration * 100),
                "Actual Rows": int(duration * 100)
            }
            report = self.analyze_query(sql, fake_explain)
            report["logged_duration_ms"] = duration
            report["source_engine"] = entry.get("engine", "generic")
            analyzed_queries.append(report)

        return {
            "total_queries_found": len(entries),
            "analyzed_count": len(analyzed_queries),
            "slowest_queries": analyzed_queries
        }

    def _explain_in_natural_language(self, diagnosis: Dict[str, Any]) -> str:
        """Produit une explication pédagogique d'un rapport de diagnostic."""
        issues_summary = "; ".join([d["message"] for d in diagnosis.get("diagnostics", [])])
        system_prompt = (
            "Tu es un mentor DBA pédagogue. Explique simplement au développeur pourquoi sa requête "
            "est lente et ce qu'il doit faire pour y remédier sans jargon inaccessible."
        )
        user_prompt = f"Goulots détectés : {issues_summary}. Score de santé : {diagnosis.get('health_score')}/100."
        return self.llm.complete(system_prompt, user_prompt)
