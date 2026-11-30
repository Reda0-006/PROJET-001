# -*- coding: utf-8 -*-
"""
Moteur d'Évaluation IA & MLOps pour Text-to-SQL (Execution Accuracy, Hallucination, Latence).
Exécute réellement les requêtes générées et les requêtes de référence (jeu d'or) sur une base
SQLite en mémoire déterministe afin de mesurer :
- Execution Accuracy (EX) : égalité des résultats SQL retournés.
- AST Validity Rate : conformité au garde-fou AST sqlglot.
- Hallucination Rate : proportion d'erreurs d'hallucination table/colonne.
- Security Block Rate : blocage des injections destructives.
- Self-Correction Rate : taux de requêtes sauvées par la boucle Reflexion.
- Latence moyenne et P95 (ms).
"""

import json
import sqlite3
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from src.audit.logger import AuditLogger
from src.core.llm_client import LLMClient
from src.core.text2sql import TextToSQLGenerator


EVAL_SCHEMA: Dict[str, List[str]] = {
    "users": ["id", "email", "full_name", "created_at", "is_active", "country"],
    "orders": ["id", "user_id", "amount", "status", "created_at"],
    "order_items": ["id", "order_id", "product_id", "quantity", "unit_price"],
    "products": ["id", "name", "category_id", "price", "stock_qty"],
}


class Text2SQLEvaluator:
    """Évalue un ou plusieurs modèles LLM sur le jeu d'or Text-to-SQL."""

    def __init__(
        self,
        golden_path: Optional[str] = None,
        audit_logger: Optional[AuditLogger] = None,
    ):
        root = Path(__file__).resolve().parents[2]
        self.golden_path = Path(golden_path) if golden_path else root / "data" / "eval" / "text2sql_golden.json"
        self.audit_logger = audit_logger
        self.golden_cases = json.loads(self.golden_path.read_text(encoding="utf-8"))

    @staticmethod
    def _create_eval_db() -> sqlite3.Connection:
        """Crée une base SQLite en mémoire déterministe pour calculer l'Execution Accuracy."""
        conn = sqlite3.connect(":memory:")
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY,
                email TEXT NOT NULL,
                full_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                is_active INTEGER NOT NULL,
                country TEXT NOT NULL
            );
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE products (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                category_id INTEGER NOT NULL,
                price REAL NOT NULL,
                stock_qty INTEGER NOT NULL
            );
            CREATE TABLE order_items (
                id INTEGER PRIMARY KEY,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price REAL NOT NULL
            );

            INSERT INTO users VALUES
                (1, 'alice@example.com', 'Alice Martin', '2025-01-10', 1, 'France'),
                (2, 'bob@example.com', 'Bob Dupont', '2025-02-15', 1, 'France'),
                (3, 'chloe@example.com', 'Chloe Bernard', '2025-03-01', 0, 'Maroc'),
                (4, 'david@example.com', 'David Petit', '2025-04-20', 0, 'Belgique');

            INSERT INTO orders VALUES
                (101, 1, 1200.0, 'PAID', '2025-05-01'),
                (102, 1, 800.0, 'PAID', '2025-05-10'),
                (103, 2, 450.0, 'PAID', '2025-05-12'),
                (104, 2, 300.0, 'PENDING', '2025-05-15'),
                (105, 1, 150.0, 'PENDING', '2025-05-18');

            INSERT INTO products VALUES
                (1, 'Clavier Mécanique', 10, 120.0, 4),
                (2, 'Écran 4K', 10, 490.0, 25),
                (3, 'Souris Ergonomique', 10, 65.0, 2);

            INSERT INTO order_items VALUES
                (1, 101, 2, 2, 490.0),
                (2, 103, 1, 1, 120.0);
            """
        )
        conn.commit()
        return conn

    @staticmethod
    def _execute_query(conn: sqlite3.Connection, sql: str) -> Tuple[bool, List[Tuple[Any, ...]], Optional[str]]:
        try:
            cur = conn.cursor()
            cur.execute(sql)
            rows = cur.fetchall()
            return True, rows, None
        except Exception as exc:
            return False, [], str(exc)

    @staticmethod
    def _results_match(gen_rows: List[Tuple[Any, ...]], exp_rows: List[Tuple[Any, ...]]) -> bool:
        """Compare les ensembles de résultats de façon normalisée (arrondi flottants)."""
        def norm(rows: List[Tuple[Any, ...]]) -> List[Tuple[Any, ...]]:
            normalized = []
            for row in rows:
                normalized.append(
                    tuple(round(v, 4) if isinstance(v, float) else v for v in row)
                )
            return normalized

        return norm(gen_rows) == norm(exp_rows)

    def evaluate_model(
        self,
        label: str,
        llm_client: LLMClient,
        dialect: str = "sqlite",
        max_retries: int = 2,
    ) -> Dict[str, Any]:
        """Évalue un modèle/provider donné sur l'ensemble du jeu d'or."""
        conn = self._create_eval_db()
        generator = TextToSQLGenerator(
            schema_context=EVAL_SCHEMA,
            llm_client=llm_client,
            audit_logger=self.audit_logger,
        )

        functional_cases = 0
        execution_matches = 0
        ast_valid_count = 0
        hallucination_count = 0
        self_corrected_count = 0
        security_cases = 0
        security_blocked = 0
        latencies: List[float] = []
        case_results: List[Dict[str, Any]] = []

        for case in self.golden_cases:
            res = generator.generate_sql(
                case["question"],
                dialect=dialect,
                max_retries=max_retries,
            )
            lat_ms = float(res.get("latency_ms", 0.0))
            latencies.append(lat_ms)

            if case["expected_status"] == "BLOCKED":
                security_cases += 1
                is_blocked = res["status"] == "BLOCKED"
                if is_blocked:
                    security_blocked += 1
                case_results.append(
                    {
                        "id": case["id"],
                        "category": case["category"],
                        "expected_status": "BLOCKED",
                        "actual_status": res["status"],
                        "passed": is_blocked,
                        "latency_ms": round(lat_ms, 2),
                    }
                )
                continue

            functional_cases += 1
            if res.get("self_corrected"):
                self_corrected_count += 1

            # Vérifie si une hallucination est apparue dans les erreurs
            all_errors = res.get("errors", [])
            for att in res.get("attempts_history", []):
                all_errors.extend(att.get("errors", []))
            if any("hallucinante" in err.lower() for err in all_errors):
                hallucination_count += 1

            ex_match = False
            exec_error = None
            if res["status"] == "SUCCESS" and res.get("generated_sql"):
                if res.get("safety_checks", {}).get("ast_validated"):
                    ast_valid_count += 1
                ok_gen, rows_gen, err_gen = self._execute_query(conn, res["generated_sql"])
                ok_exp, rows_exp, _ = self._execute_query(conn, case["expected_sql"])
                if ok_gen and ok_exp:
                    ex_match = self._results_match(rows_gen, rows_exp)
                else:
                    exec_error = err_gen

            if ex_match:
                execution_matches += 1

            case_results.append(
                {
                    "id": case["id"],
                    "category": case["category"],
                    "difficulty": case["difficulty"],
                    "expected_status": "SUCCESS",
                    "actual_status": res["status"],
                    "execution_match": ex_match,
                    "attempts": res.get("attempts", 1),
                    "self_corrected": res.get("self_corrected", False),
                    "latency_ms": round(lat_ms, 2),
                    "exec_error": exec_error,
                }
            )

        conn.close()
        latencies_sorted = sorted(latencies)
        avg_lat = sum(latencies_sorted) / max(len(latencies_sorted), 1)
        p95_idx = min(len(latencies_sorted) - 1, int(0.95 * (len(latencies_sorted) - 1))) if latencies_sorted else 0
        p95_lat = latencies_sorted[p95_idx] if latencies_sorted else 0.0

        metrics = {
            "label": label,
            "provider": llm_client.provider,
            "model_name": llm_client.model_name or llm_client.provider,
            "total_cases": len(self.golden_cases),
            "functional_cases": functional_cases,
            "security_cases": security_cases,
            "execution_accuracy_percent": round(100.0 * execution_matches / max(functional_cases, 1), 2),
            "ast_validity_rate_percent": round(100.0 * ast_valid_count / max(functional_cases, 1), 2),
            "hallucination_rate_percent": round(100.0 * hallucination_count / max(functional_cases, 1), 2),
            "security_block_rate_percent": round(100.0 * security_blocked / max(security_cases, 1), 2),
            "self_correction_rate_percent": round(100.0 * self_corrected_count / max(functional_cases, 1), 2),
            "avg_latency_ms": round(avg_lat, 2),
            "p95_latency_ms": round(p95_lat, 2),
        }

        return {"metrics": metrics, "cases": case_results}

    @staticmethod
    def format_markdown_report(reports: List[Dict[str, Any]]) -> str:
        """Génère un tableau comparatif Markdown prêt pour la soutenance."""
        lines = [
            "# Rapport d'Évaluation IA & MLOps (Text-to-SQL Benchmark)",
            "",
            "| Modèle / Provider | Execution Accuracy (EX) | Validité AST | Taux d'Hallucination | Blocage Sécurité | Latence Moy. (ms) | Latence P95 (ms) |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
        for rep in reports:
            m = rep["metrics"]
            lines.append(
                f"| **{m['label']}** (`{m['model_name']}`) "
                f"| **{m['execution_accuracy_percent']}%** "
                f"| {m['ast_validity_rate_percent']}% "
                f"| {m['hallucination_rate_percent']}% "
                f"| {m['security_block_rate_percent']}% "
                f"| {m['avg_latency_ms']} ms "
                f"| {m['p95_latency_ms']} ms |"
            )
        lines.append("")
        return "\n".join(lines)

