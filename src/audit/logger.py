# -*- coding: utf-8 -*-
"""
Module de Journalisation et d'Audit Trail (Partie 8).
Assure la traçabilité complète de tous les audits, diagnostics et recommandations.
Stocke les événements dans une base d'audit persistante (SQLite ou JSONL).
"""

import sqlite3
import json
import os
import datetime
from typing import Dict, Any, List, Optional

class AuditLogger:
    """Enregistre et consulte l'historique d'audit des requêtes et décisions DBA."""

    def __init__(self, db_path: str = "dba_audit_trail.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """Initialise la table d'audit si elle n'existe pas."""
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            user_id TEXT NOT NULL,
            environment TEXT NOT NULL,
            fingerprint TEXT NOT NULL,
            action_status TEXT NOT NULL,
            health_score INTEGER,
            recommended_ddl TEXT,
            simulated_gain_percent REAL,
            raw_details TEXT
        );
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS llm_traces (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            task_type TEXT NOT NULL,
            provider TEXT NOT NULL,
            model_name TEXT,
            latency_ms REAL NOT NULL,
            prompt_chars INTEGER NOT NULL,
            response_chars INTEGER NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 1,
            self_corrected INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL,
            confidence REAL,
            error_summary TEXT
        );
        """)
        conn.commit()
        conn.close()

    def log_event(
        self,
        user_id: str,
        fingerprint: str,
        action_status: str,
        health_score: Optional[int] = None,
        recommended_ddl: Optional[str] = None,
        simulated_gain_percent: Optional[float] = None,
        environment: str = "production",
        details: Optional[Dict[str, Any]] = None
    ) -> int:
        """Enregistre un événement d'audit et retourne son identifiant unique."""
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute("""
        INSERT INTO audit_logs (
            timestamp, user_id, environment, fingerprint, action_status,
            health_score, recommended_ddl, simulated_gain_percent, raw_details
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            now,
            user_id,
            environment,
            fingerprint,
            action_status,
            health_score,
            recommended_ddl,
            simulated_gain_percent,
            json.dumps(details or {}, ensure_ascii=False)
        ))
        log_id = cur.lastrowid
        conn.commit()
        conn.close()
        return log_id

    def get_recent_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Récupère les derniers événements d'audit enregistrés."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?;", (limit,))
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return rows

    def export_summary(self) -> Dict[str, Any]:
        """Génère des statistiques d'audit pour le tableau de bord de gouvernance DBA."""
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM audit_logs;")
        total = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM audit_logs WHERE action_status = 'BLOCKED';")
        blocked = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM audit_logs WHERE action_status = 'SUCCESS';")
        success = cur.fetchone()[0]

        cur.execute("SELECT AVG(simulated_gain_percent) FROM audit_logs WHERE simulated_gain_percent IS NOT NULL;")
        avg_gain = cur.fetchone()[0] or 0.0

        conn.close()
        return {
            "total_audits": total,
            "blocked_dangerous_queries": blocked,
            "successful_audits": success,
            "average_simulated_gain_percent": round(avg_gain, 2)
        }

    def log_llm_trace(
        self,
        task_type: str,
        provider: str,
        model_name: Optional[str],
        latency_ms: float,
        prompt_chars: int,
        response_chars: int,
        attempts: int = 1,
        self_corrected: bool = False,
        status: str = "SUCCESS",
        confidence: Optional[float] = None,
        error_summary: Optional[str] = None,
    ) -> int:
        """Enregistre une trace d'observabilité LLM (latence, modèle, tentatives, auto-correction)."""
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO llm_traces (
                timestamp, task_type, provider, model_name, latency_ms,
                prompt_chars, response_chars, attempts, self_corrected,
                status, confidence, error_summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                now,
                task_type,
                provider,
                model_name or "default",
                round(float(latency_ms), 3),
                int(prompt_chars),
                int(response_chars),
                int(attempts),
                1 if self_corrected else 0,
                status,
                confidence,
                error_summary,
            ),
        )
        trace_id = cur.lastrowid
        conn.commit()
        conn.close()
        return trace_id

    def get_recent_llm_traces(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Récupère les dernières traces d'observabilité LLM."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT * FROM llm_traces ORDER BY id DESC LIMIT ?;", (limit,))
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return rows

    def export_llm_observability(self) -> Dict[str, Any]:
        """Calcule les KPI d'observabilité MLOps (latence, taux de succès, auto-correction, providers)."""
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM llm_traces;")
        total = cur.fetchone()[0]

        if total == 0:
            conn.close()
            return {
                "total_llm_calls": 0,
                "success_rate_percent": 0.0,
                "self_correction_rate_percent": 0.0,
                "avg_latency_ms": 0.0,
                "p95_latency_ms": 0.0,
                "avg_confidence": 0.0,
                "by_provider": {},
            }

        cur.execute("SELECT COUNT(*) FROM llm_traces WHERE status = 'SUCCESS';")
        success_count = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM llm_traces WHERE self_corrected = 1;")
        self_corr_count = cur.fetchone()[0]

        cur.execute("SELECT latency_ms FROM llm_traces ORDER BY latency_ms ASC;")
        latencies = [r[0] for r in cur.fetchall()]
        avg_lat = sum(latencies) / len(latencies)
        p95_idx = min(len(latencies) - 1, int(0.95 * (len(latencies) - 1)))
        p95_lat = latencies[p95_idx]

        cur.execute("SELECT AVG(confidence) FROM llm_traces WHERE confidence IS NOT NULL;")
        avg_conf = cur.fetchone()[0] or 0.0

        cur.execute(
            """
            SELECT provider, COUNT(*), AVG(latency_ms)
            FROM llm_traces
            GROUP BY provider;
            """
        )
        by_provider = {
            row[0]: {"calls": row[1], "avg_latency_ms": round(row[2], 2)}
            for row in cur.fetchall()
        }
        conn.close()

        return {
            "total_llm_calls": total,
            "success_rate_percent": round(100.0 * success_count / total, 2),
            "self_correction_rate_percent": round(100.0 * self_corr_count / total, 2),
            "avg_latency_ms": round(avg_lat, 2),
            "p95_latency_ms": round(p95_lat, 2),
            "avg_confidence": round(avg_conf, 4),
            "by_provider": by_provider,
        }

