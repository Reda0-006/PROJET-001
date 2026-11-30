# -*- coding: utf-8 -*-
"""
Connecteur PostgreSQL Haute Performance (Lecture Seule).
Prend en charge psycopg / psycopg2 ou un pool de connexions standard.
Génère les plans d'exécution EXPLAIN (FORMAT JSON, COSTS, BUFFERS).
"""

import json
import re
from typing import Dict, Any, List, Optional
from .base import BaseDBConnector

class PostgresConnector(BaseDBConnector):
    """Connecteur PostgreSQL sécurisé pour l'Agent DBA."""

    def __init__(self, connection_string: str):
        self.connection_string = connection_string
        self.connection = None

    def connect(self) -> None:
        try:
            import psycopg2
            from psycopg2.extras import RealDictCursor
            self.connection = psycopg2.connect(self.connection_string, cursor_factory=RealDictCursor)
            # Forcer la session en lecture seule pour une sécurité totale
            with self.connection.cursor() as cur:
                cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY;")
        except ImportError:
            try:
                import psycopg
                self.connection = psycopg.connect(self.connection_string)
            except ImportError:
                raise ImportError("Veuillez installer psycopg2 ('pip install psycopg2-binary') ou psycopg3 pour utiliser le connecteur PostgreSQL.")

    def close(self) -> None:
        if self.connection:
            self.connection.close()
            self.connection = None

    def get_schema_metadata(self) -> Dict[str, List[str]]:
        """Extrait le catalogue des tables publiques et leurs colonnes."""
        if not self.connection:
            self.connect()

        query = """
        SELECT table_name, column_name 
        FROM information_schema.columns 
        WHERE table_schema = 'public' 
        ORDER BY table_name, ordinal_position;
        """
        schema = {}
        with self.connection.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()
            for r in rows:
                tbl = r["table_name"] if isinstance(r, dict) else r[0]
                col = r["column_name"] if isinstance(r, dict) else r[1]
                if tbl not in schema:
                    schema[tbl] = []
                schema[tbl].append(col)
        return schema

    def get_explain_plan(self, query: str) -> Dict[str, Any]:
        """
        Exécute un EXPLAIN non destructif (FORMAT JSON).
        N'utilise jamais ANALYZE sur des requêtes non vérifiées.
        """
        if not self.connection:
            self.connect()

        # Nettoyage
        clean_query = query.strip().rstrip(";")
        explain_sql = f"EXPLAIN (FORMAT JSON, COSTS, BUFFERS) {clean_query};"

        with self.connection.cursor() as cur:
            cur.execute(explain_sql)
            raw = cur.fetchone()
            plan_json = raw["QUERY PLAN"] if isinstance(raw, dict) else raw[0]
            if isinstance(plan_json, str):
                plan_json = json.loads(plan_json)
            return plan_json[0] if isinstance(plan_json, list) else plan_json

    def execute_read_only(self, query: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Exécution strictement confinée aux SELECT."""
        if not self.connection:
            self.connect()

        if not re.match(r"^\s*SELECT\b", query, re.IGNORECASE):
            raise PermissionError("Action interdite : Seuls les SELECT sont autorisés.")

        with self.connection.cursor() as cur:
            cur.execute(query)
            return cur.fetchmany(limit)

    def get_pg_stat_statements(self, limit: int = 10, min_calls: int = 1) -> List[Dict[str, Any]]:
        """
        Interroge directement la vue système PostgreSQL pg_stat_statements
        pour extraire les requêtes les plus coûteuses par temps total d'exécution.
        """
        if not self.connection:
            self.connect()

        query = """
        SELECT
            query,
            calls,
            ROUND(total_exec_time::numeric, 2) AS total_exec_time_ms,
            ROUND(mean_exec_time::numeric, 2) AS mean_exec_time_ms,
            rows
        FROM pg_stat_statements
        WHERE calls >= %s
          AND query NOT ILIKE '%%pg_stat_statements%%'
        ORDER BY total_exec_time DESC
        LIMIT %s;
        """
        try:
            with self.connection.cursor() as cur:
                cur.execute(query, (min_calls, limit))
                rows = cur.fetchall()
                results = []
                for r in rows:
                    if isinstance(r, dict):
                        results.append(dict(r))
                    else:
                        results.append(
                            {
                                "query": r[0],
                                "calls": r[1],
                                "total_exec_time_ms": float(r[2]),
                                "mean_exec_time_ms": float(r[3]),
                                "rows": r[4],
                            }
                        )
                return results
        except Exception as exc:
            return [{"supported": False, "error": f"pg_stat_statements indisponible : {exc}"}]

    def get_existing_indexes(self, table_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """Extrait les définitions d'index existants depuis pg_indexes."""
        if not self.connection:
            self.connect()

        if table_name:
            query = """
            SELECT indexname, tablename, indexdef
            FROM pg_indexes
            WHERE schemaname = 'public' AND tablename = %s
            ORDER BY tablename, indexname;
            """
            params = (table_name,)
        else:
            query = """
            SELECT indexname, tablename, indexdef
            FROM pg_indexes
            WHERE schemaname = 'public'
            ORDER BY tablename, indexname;
            """
            params = ()

        with self.connection.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
            results = []
            for r in rows:
                if isinstance(r, dict):
                    results.append(dict(r))
                else:
                    results.append({"indexname": r[0], "tablename": r[1], "indexdef": r[2]})
            return results

    def get_index_usage_stats(self) -> List[Dict[str, Any]]:
        """
        Extrait les statistiques d'utilisation des index (pg_stat_user_indexes + taille disque)
        pour détecter les index inutilisés (idx_scan == 0).
        """
        if not self.connection:
            self.connect()

        query = """
        SELECT
            s.relname AS table_name,
            s.indexrelname AS index_name,
            s.idx_scan,
            pg_relation_size(s.indexrelid) AS size_bytes,
            i.indisprimary AS is_primary,
            i.indisunique AS is_unique
        FROM pg_stat_user_indexes s
        JOIN pg_index i ON i.indexrelid = s.indexrelid
        WHERE s.schemaname = 'public'
        ORDER BY s.idx_scan ASC, size_bytes DESC;
        """
        with self.connection.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()
            results = []
            for r in rows:
                if isinstance(r, dict):
                    results.append(dict(r))
                else:
                    results.append(
                        {
                            "table_name": r[0],
                            "index_name": r[1],
                            "idx_scan": r[2],
                            "size_bytes": r[3],
                            "is_primary": bool(r[4]),
                            "is_unique": bool(r[5]),
                        }
                    )
            return results

