# -*- coding: utf-8 -*-
"""
Script CLI de Benchmark Comparatif LLM (Évaluation IA & MLOps).
Compare les providers disponibles (Fallback Déterministe + Ollama / Gemini si actifs)
sur le jeu d'or data/eval/text2sql_golden.json et exporte un rapport JSON & Markdown
dans reports/llm_eval_report.{json,md}.
"""

import json
import os
from pathlib import Path

from src.audit.logger import AuditLogger
from src.core.llm_client import LLMClient
from src.evaluation.evaluator import Text2SQLEvaluator


def main() -> None:
    root = Path(__file__).resolve().parent
    reports_dir = root / "reports"
    reports_dir.mkdir(exist_ok=True)

    audit_logger = AuditLogger(db_path=str(root / "dba_audit_trail.db"))
    evaluator = Text2SQLEvaluator(audit_logger=audit_logger)

    candidates = [
        ("Fallback Déterministe", LLMClient(provider="deterministic_fallback")),
    ]

    # Ajoute Ollama automatiquement s'il tourne en local
    ollama_probe = LLMClient(provider="ollama")
    if ollama_probe._is_ollama_alive():
        candidates.append((f"Ollama ({ollama_probe.model_name or 'qwen2.5-coder:1.5b'})", ollama_probe))

    # Ajoute Gemini automatiquement si GEMINI_API_KEY est configurée
    if os.getenv("GEMINI_API_KEY"):
        candidates.append(("Google Gemini", LLMClient(provider="gemini")))

    results = []
    for label, client in candidates:
        print(f"▶ Évaluation de : {label}...")
        res = evaluator.evaluate_model(label=label, llm_client=client)
        results.append(res)

    md_report = evaluator.format_markdown_report(results)
    obs_summary = audit_logger.export_llm_observability()

    (reports_dir / "llm_eval_report.md").write_text(md_report, encoding="utf-8")
    (reports_dir / "llm_eval_report.json").write_text(
        json.dumps({"benchmark": results, "observability": obs_summary}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\n" + md_report)
    print(f"Observabilité LLM (dba_audit_trail.db) : {obs_summary}")
    print(f"Rapports sauvegardés dans : {reports_dir}/llm_eval_report.md et .json")


if __name__ == "__main__":
    main()

