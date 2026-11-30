# -*- coding: utf-8 -*-
"""
Connecteur SQLite (Autonome et Zéro Dépendance).
Idéal pour les tests locaux, les démonstrations immédiates et l'audit de bases embarquées.
"""

import sqlite3
import re
from typing import Dict, Any, List
from .base import BaseDBConnector

class SQLiteConnector(BaseDBConnector):
    """Connecteur SQLite avec support d'EXPLAIN QUERY PLAN et inspection de catalogue."""

    def __init__(self, db_path: str = ":memory:"):
        self.db_path = db_path
        self.connection: sqlite3.Connection = None

    def connect(self) -> None:
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row

    def close(self) -> None:
        if self.connection:
            self.connection.close()
            self.connection = None

    def get_schema_metadata(self) -> Dict[str, List[str]]:
        """Interroge sqlite_master et table_info pour extraire le schéma."""
        if not self.connection:
            self.connect()

        cursor = self.connection.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
        tables = [row["name"] for row in cursor.fetchall()]

        schema = {}
        for tbl in tables:
            cursor.execute(f"PRAGMA table_info({tbl});")
            schema[tbl] = [col["name"] for col in cursor.fetchall()]
        
        cursor.close()
        return schema

    def get_explain_plan(self, query: str) -> Dict[str, Any]:
        """
        Exécute EXPLAIN QUERY PLAN et convertit le résultat
        en structure compatible avec l'Analyzeur de l'Agent.
        """
        if not self.connection:
            self.connect()

        cursor = self.connection.cursor()
        cursor.execute(f"EXPLAIN QUERY PLAN {query}")
        rows = cursor.fetchall()
        cursor.close()

        plan_steps = []
        is_seq_scan = False
        scanned_table = ""

        for r in rows:
            detail = r["detail"] if "detail" in r.keys() else r[3]
            plan_steps.append(detail)
            # Détection d'un SCAN TABLE (Full Table Scan SQLite)
            scan_match = re.search(r"\bSCAN\s+(?:TABLE\s+)?([a-zA-Z_]\w*)", detail, re.IGNORECASE)
            if scan_match and "USING INDEX" not in detail.upper():
                is_seq_scan = True
                scanned_table = scan_match.group(1)

        # Mapping vers le modèle unifié de l'Agent
        node_type = "Seq Scan" if is_seq_scan else "Index Scan"
        return {
            "Node Type": node_type,
            "Relation Name": scanned_table or "unknown_table",
            "Total Cost": 15000.0 if is_seq_scan else 25.0,
            "Plan Rows": 50000 if is_seq_scan else 5,
            "Actual Rows": 50000 if is_seq_scan else 5,
            "Raw Plan": plan_steps
        }

    def execute_read_only(self, query: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Exécution sécurisée de requêtes de consultation."""
        if not self.connection:
            self.connect()

        # Blocage de sécurité
        if not re.match(r"^\s*SELECT\b", query, re.IGNORECASE):
            raise PermissionError("Seules les requêtes SELECT sont autorisées en mode lecture seule.")

        cursor = self.connection.cursor()
        cursor.execute(query)
        rows = cursor.fetchmany(limit)
        results = [dict(row) for row in rows]
        cursor.close()
        return results

