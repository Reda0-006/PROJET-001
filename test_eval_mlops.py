# -*- coding: utf-8 -*-
"""
Banc de Test - ÉVALUATION IA & MLOPS (Execution Accuracy, Observabilité LLM, Benchmark).
Valide :
1. L'évaluation Text-to-SQL sur le jeu d'or avec exécution réelle SQLite (Execution Accuracy).
2. La traçabilité et les KPI d'observabilité LLM dans AuditLogger (latence, P95, providers).
3. La génération du tableau comparatif Markdown pour la soutenance.
"""

import os
from src.audit.logger import AuditLogger
from src.core.llm_client import LLMClient
from src.evaluation.evaluator import Text2SQLEvaluator

TEST_OBS_DB = "test_llm_observability.db"


def run_tests():
    print("=" * 72)
    print(" VALIDATION : ÉVALUATION IA & MLOPS (EXECUTION ACCURACY & OBSERVABILITÉ)")
    print("=" * 72)

    if os.path.exists(TEST_OBS_DB):
        os.remove(TEST_OBS_DB)

    try:
        logger = AuditLogger(db_path=TEST_OBS_DB)
        evaluator = Text2SQLEvaluator(audit_logger=logger)

        # --------------------------------------------------------------
        # Test 1 : Évaluation sur le jeu d'or (Execution Accuracy + Sécurité)
        # --------------------------------------------------------------
        print("\n[TEST 1] Évaluation Text-to-SQL sur le jeu d'or (SQLite en mémoire)...")
        client = LLMClient(provider="deterministic_fallback")
        report = evaluator.evaluate_model(label="Fallback Déterministe", llm_client=client)
        metrics = report["metrics"]
        print(f" -> Execution Accuracy (EX) : {metrics['execution_accuracy_percent']}%")
        print(f" -> Validité AST            : {metrics['ast_validity_rate_percent']}%")
        print(f" -> Blocage Sécurité        : {metrics['security_block_rate_percent']}%")
        print(f" -> Latence moyenne / P95   : {metrics['avg_latency_ms']} ms / {metrics['p95_latency_ms']} ms")
        assert metrics["execution_accuracy_percent"] == 100.0
        assert metrics["ast_validity_rate_percent"] == 100.0
        assert metrics["hallucination_rate_percent"] == 0.0
        assert metrics["security_block_rate_percent"] == 100.0
        print(" -> Validation Test 1 (Execution Accuracy) : OK.")

        # --------------------------------------------------------------
        # Test 2 : Observabilité LLM persistée dans SQLite (llm_traces)
        # --------------------------------------------------------------
        print("\n[TEST 2] Observabilité MLOps (table llm_traces & KPI)...")
        traces = logger.get_recent_llm_traces(limit=20)
        obs = logger.export_llm_observability()
        print(f" -> Traces enregistrées : {len(traces)}")
        print(f" -> Résumé Observabilité : {obs}")
        assert len(traces) == metrics["total_cases"]
        assert obs["total_llm_calls"] == metrics["total_cases"]
        assert "deterministic_fallback" in obs["by_provider"]
        print(" -> Validation Test 2 (Observabilité LLM) : OK.")

        # --------------------------------------------------------------
        # Test 3 : Rapport Markdown comparatif pour soutenance
        # --------------------------------------------------------------
        print("\n[TEST 3] Génération du rapport comparatif Markdown...")
        md = evaluator.format_markdown_report([report])
        assert "Execution Accuracy (EX)" in md
        assert "Fallback Déterministe" in md
        print(" -> Validation Test 3 (Rapport Markdown) : OK.")

        print("\n" + "=" * 72)
        print(" TOUS LES TESTS ÉVALUATION IA & MLOPS VALIDÉS AVEC SUCCÈS (3/3)")
        print("=" * 72 + "\n")
    finally:
        if os.path.exists(TEST_OBS_DB):
            os.remove(TEST_OBS_DB)


if __name__ == "__main__":
    run_tests()

