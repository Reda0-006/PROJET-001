# -*- coding: utf-8 -*-
"""
Connecteur MySQL / MariaDB (Lecture Seule).
Prend en charge pymysql ou mysql-connector-python.
Enforce la session en lecture seule et extrait les plans d'exécution au format JSON.
"""

import json
import re
from typing import Dict, Any, List, Optional
from .base import BaseDBConnector

class MySQLConnector(BaseDBConnector):
    """Connecteur MySQL / MariaDB sécurisé avec isolation en lecture seule."""

    def __init__(self, host: str, user: str, password: str, database: str, port: int = 3306):
        self.host = host
        self.user = user
        self.password = password
        self.database = database
        self.port = port
        self.connection = None

    def connect(self) -> None:
        try:
            import pymysql
            self.connection = pymysql.connect(
                host=self.host,
                user=self.user,
                password=self.password,
                database=self.database,
                port=self.port,
                cursorclass=pymysql.cursors.DictCursor
            )
            # Verrouillage strict en session READ ONLY
            with self.connection.cursor() as cur:
                cur.execute("SET SESSION TRANSACTION READ ONLY;")
        except ImportError:
            try:
                import mysql.connector
                self.connection = mysql.connector.connect(
                    host=self.host,
                    user=self.user,
                    password=self.password,
                    database=self.database,
                    port=self.port
                )
                with self.connection.cursor() as cur:
                    cur.execute("SET SESSION TRANSACTION READ ONLY;")
            except ImportError:
                raise ImportError("Veuillez installer 'pymysql' ou 'mysql-connector-python' pour connecter une base MySQL.")

    def close(self) -> None:
        if self.connection:
            self.connection.close()
            self.connection = None

    def get_schema_metadata(self) -> Dict[str, List[str]]:
        """Extrait les tables et colonnes de la base depuis information_schema."""
        if not self.connection:
            self.connect()

        query = """
        SELECT table_name, column_name 
        FROM information_schema.columns 
        WHERE table_schema = %s 
        ORDER BY table_name, ordinal_position;
        """
        schema = {}
        with self.connection.cursor() as cur:
            cur.execute(query, (self.database,))
            rows = cur.fetchall()
            for r in rows:
                tbl = r["table_name"] if isinstance(r, dict) else r[0]
                col = r["column_name"] if isinstance(r, dict) else r[1]
                if tbl not in schema:
                    schema[tbl] = []
                schema[tbl].append(col)
        return schema

    def get_existing_indexes(self, table_name: str) -> List[Dict[str, Any]]:
        """Extrait la liste des index existants d'une table MySQL."""
        if not self.connection:
            self.connect()

        query = """
        SELECT index_name, column_name, seq_in_index, non_unique 
        FROM information_schema.statistics 
        WHERE table_schema = %s AND table_name = %s 
        ORDER BY index_name, seq_in_index;
        """
        with self.connection.cursor() as cur:
            cur.execute(query, (self.database, table_name))
            return cur.fetchall()

    def get_explain_plan(self, query: str) -> Dict[str, Any]:
        """
        Exécute EXPLAIN FORMAT=JSON sur la requête sans l'exécuter.
        """
        if not self.connection:
            self.connect()

        clean_query = query.strip().rstrip(";")
        explain_sql = f"EXPLAIN FORMAT=JSON {clean_query};"

        with self.connection.cursor() as cur:
            cur.execute(explain_sql)
            raw = cur.fetchone()
            plan_str = raw["EXPLAIN"] if isinstance(raw, dict) else raw[0]
            plan_data = json.loads(plan_str) if isinstance(plan_str, str) else plan_str

            # Normalisation vers le modèle unifié de l'Agent
            query_block = plan_data.get("query_block", {})
            table_info = query_block.get("table", {})
            access_type = table_info.get("access_type", "ALL")

            is_seq_scan = access_type in ["ALL", "index"]
            return {
                "Node Type": "Seq Scan" if is_seq_scan else "Index Scan",
                "Relation Name": table_info.get("table_name", "mysql_table"),
                "Total Cost": float(query_block.get("cost_info", {}).get("query_cost", 1000.0)),
                "Plan Rows": int(table_info.get("rows_examined_per_scan", 1000)),
                "Actual Rows": int(table_info.get("rows_examined_per_scan", 1000)),
                "Raw Plan": plan_data
            }

    def execute_read_only(self, query: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Garantit l'exécution de requêtes SELECT uniquement."""
        if not self.connection:
            self.connect()

        if not re.match(r"^\s*SELECT\b", query, re.IGNORECASE):
            raise PermissionError("Opération rejetée : Seuls les SELECT sont autorisés en mode lecture seule.")

        with self.connection.cursor() as cur:
            cur.execute(query)
            return cur.fetchmany(limit)

