# -*- coding: utf-8 -*-
"""
Module d'Ingestion et d'Analyse du Journal des Requêtes Lentes (Slow Query Log).
Supporte les logs PostgreSQL (duration: X ms statement: ...) et MySQL (Query_time: X).
Identifie les requêtes les plus coûteuses et automatise leur diagnostic.
"""

import re
from typing import List, Dict, Any, Optional

class SlowQueryLogParser:
    """Parseur et analyseur de journaux de requêtes lentes (PostgreSQL / MySQL)."""

    # Motifs PostgreSQL : LOG:  duration: 1450.80 ms  statement: SELECT ...
    PG_PATTERN = re.compile(
        r"(?:LOG|STATEMENT):\s+duration:\s+([\d\.]+)\s+ms\s+(?:statement|execute\s*<[^>]+>):\s+(.*?)(?=(?:\n\d{4}-\d{2}-\d{2}|\n[A-Z]+:|$))",
        re.IGNORECASE | re.DOTALL
    )

    # Motifs MySQL : # Query_time: 1.450800 ... \n SELECT ...
    MYSQL_PATTERN = re.compile(
        r"#\s*Query_time:\s*([\d\.]+)\s+.*?Rows_examined:\s*(\d+).*?\n(?:SET\s+timestamp=.*?\n)?(SELECT\b.*?)(?=(?:\n#\s*Time|\n#\s*User@Host|$))",
        re.IGNORECASE | re.DOTALL
    )

    @classmethod
    def parse_log_content(cls, content: str) -> List[Dict[str, Any]]:
        """
        Extrait les requêtes lentes avec leur durée d'exécution (en millisecondes).
        Retourne une liste triée de la plus lente à la plus rapide.
        """
        entries = []

        # 1. Tentative parsing format PostgreSQL
        for match in cls.PG_PATTERN.finditer(content):
            duration_ms = float(match.group(1))
            query = match.group(2).strip().rstrip(";")
            if query and len(query) > 5:
                entries.append({
                    "duration_ms": duration_ms,
                    "engine": "postgresql",
                    "sql": query
                })

        # 2. Tentative parsing format MySQL (Query_time en secondes -> convertir en ms)
        for match in cls.MYSQL_PATTERN.finditer(content):
            duration_sec = float(match.group(1))
            rows_examined = int(match.group(2))
            query = match.group(3).strip().rstrip(";")
            if query and len(query) > 5:
                entries.append({
                    "duration_ms": round(duration_sec * 1000.0, 2),
                    "engine": "mysql",
                    "rows_examined": rows_examined,
                    "sql": query
                })

        # 3. Fallback générique : lignes avec "duration: X ms" ou requêtes SQL brutes ligne par ligne
        if not entries:
            for line in content.splitlines():
                line_clean = line.strip()
                if line_clean.upper().startswith("SELECT ") and len(line_clean) > 15:
                    entries.append({
                        "duration_ms": 1000.0,  # Valeur par défaut indicative
                        "engine": "generic",
                        "sql": line_clean.rstrip(";")
                    })

        # Tri décroissant par durée d'exécution (les plus coûteuses d'abord)
        entries.sort(key=lambda x: x["duration_ms"], reverse=True)
        return entries

    @classmethod
    def parse_file(cls, file_path: str) -> List[Dict[str, Any]]:
        """Lit un fichier de log et extrait les requêtes lentes."""
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        return cls.parse_log_content(content)

