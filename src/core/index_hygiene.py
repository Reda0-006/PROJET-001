# -*- coding: utf-8 -*-
"""
Module d'Hygiène d'Indexation SGBD (Data Engineering & Optimisation PostgreSQL/MySQL).
Détecte :
1. Si un index candidat est déjà couvert par un index existant (règle du préfixe gauche B-Tree).
2. Les index redondants (doublons ou préfixes stricts d'un index composite existant).
3. Les index inutilisés (idx_scan == 0 dans pg_stat_user_indexes) avec calcul d'espace récupérable
   et génération de DDL de nettoyage non-bloquant (DROP INDEX CONCURRENTLY).
"""

import re
from typing import Dict, Any, List, Optional


class IndexHygieneAnalyzer:
    """Analyseur d'hygiène d'indexation pour éviter la sur-indexation en production."""

    INDEX_DEF_RE = re.compile(
        r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:CONCURRENTLY\s+)?(?:IF\s+NOT\s+EXISTS\s+)?"
        r"(?P<name>[a-zA-Z_]\w*)\s+ON\s+(?:[a-zA-Z_]\w*\.)?(?P<table>[a-zA-Z_]\w*)"
        r"(?:\s+USING\s+\w+)?\s*\((?P<cols>[^)]+)\)",
        re.IGNORECASE,
    )

    @classmethod
    def parse_index_definition(cls, index_def: str) -> Optional[Dict[str, Any]]:
        """Extrait nom, table et liste ordonnée des colonnes depuis un DDL CREATE INDEX."""
        match = cls.INDEX_DEF_RE.search(index_def or "")
        if not match:
            return None
        raw_cols = match.group("cols").split(",")
        cols: List[str] = []
        for col in raw_cols:
            # Retire ASC/DESC/NULLS LAST et guillemets éventuels
            cleaned = re.sub(r"\b(?:ASC|DESC|NULLS\s+FIRST|NULLS\s+LAST)\b", "", col, flags=re.IGNORECASE)
            cleaned = cleaned.strip().strip('"').strip("`").lower()
            if cleaned:
                cols.append(cleaned)
        return {
            "index_name": match.group("name").lower(),
            "table_name": match.group("table").lower(),
            "columns": cols,
            "raw_def": index_def.strip(),
        }

    @classmethod
    def _normalize_indexes(cls, existing_indexes: List[Any]) -> List[Dict[str, Any]]:
        """Accepte une liste de chaînes DDL ou de dictionnaires {index_name, table_name, columns}."""
        normalized: List[Dict[str, Any]] = []
        for idx in existing_indexes or []:
            if isinstance(idx, str):
                parsed = cls.parse_index_definition(idx)
                if parsed:
                    normalized.append(parsed)
                else:
                    # Repli pour noms d'index simples passés comme chaîne
                    normalized.append(
                        {
                            "index_name": idx.lower().strip(),
                            "table_name": "",
                            "columns": [],
                            "raw_def": idx,
                        }
                    )
            elif isinstance(idx, dict):
                if "columns" in idx and isinstance(idx["columns"], list):
                    normalized.append(
                        {
                            "index_name": str(idx.get("index_name", idx.get("indexname", ""))).lower(),
                            "table_name": str(idx.get("table_name", idx.get("tablename", ""))).lower(),
                            "columns": [str(c).lower().strip() for c in idx["columns"]],
                            "raw_def": idx.get("indexdef", ""),
                        }
                    )
                elif "indexdef" in idx:
                    parsed = cls.parse_index_definition(idx["indexdef"])
                    if parsed:
                        normalized.append(parsed)
        return normalized

    @classmethod
    def is_covered_by_existing(
        cls,
        table_name: str,
        candidate_columns: List[str],
        existing_indexes: List[Any],
        candidate_name: str = "",
    ) -> Dict[str, Any]:
        """
        Vérifie selon la règle du préfixe gauche B-Tree si les colonnes candidates
        sont déjà couvertes par un index existant sur la même table.
        Exemple : un index existant (status, amount, created_at) couvre (status, amount),
        mais un index (amount, status) NE couvre PAS (status, amount).
        """
        cand_cols = [c.lower().strip() for c in candidate_columns]
        tbl = table_name.lower().strip()
        cand_name_l = candidate_name.lower().strip()

        for idx in cls._normalize_indexes(existing_indexes):
            if cand_name_l and idx["index_name"] == cand_name_l:
                return {"is_covered": True, "covering_index": idx["index_name"], "reason": "Nom d'index identique déjà présent."}
            if idx["table_name"] and idx["table_name"] != tbl:
                continue
            ex_cols = idx["columns"]
            if ex_cols and len(ex_cols) >= len(cand_cols) and ex_cols[: len(cand_cols)] == cand_cols:
                return {
                    "is_covered": True,
                    "covering_index": idx["index_name"],
                    "covering_columns": ex_cols,
                    "reason": (
                        f"Déjà couvert par le préfixe gauche de '{idx['index_name']}' "
                        f"({', '.join(ex_cols)})."
                    ),
                }

        return {"is_covered": False, "covering_index": None, "reason": None}

    @classmethod
    def find_redundant_indexes(
        cls,
        existing_indexes: List[Any],
        dialect: str = "postgresql",
    ) -> List[Dict[str, Any]]:
        """
        Identifie les index redondants (doublons exacts ou préfixe gauche d'un index plus large
        sur la même table) et propose un DDL DROP INDEX non-bloquant.
        """
        normalized = cls._normalize_indexes(existing_indexes)
        redundant: List[Dict[str, Any]] = []
        seen_redundant: set = set()

        for i, idx_a in enumerate(normalized):
            if not idx_a["columns"] or idx_a["index_name"] in seen_redundant:
                continue
            for j, idx_b in enumerate(normalized):
                if i == j or not idx_b["columns"]:
                    continue
                if idx_a["table_name"] != idx_b["table_name"]:
                    continue

                cols_a = idx_a["columns"]
                cols_b = idx_b["columns"]

                is_strict_prefix = len(cols_b) > len(cols_a) and cols_b[: len(cols_a)] == cols_a
                is_exact_duplicate = cols_a == cols_b and i > j

                if is_strict_prefix or is_exact_duplicate:
                    seen_redundant.add(idx_a["index_name"])
                    drop_ddl = (
                        f"DROP INDEX CONCURRENTLY IF EXISTS {idx_a['index_name']};"
                        if dialect.lower() == "postgresql"
                        else f"DROP INDEX {idx_a['index_name']} ON {idx_a['table_name']};"
                    )
                    redundant.append(
                        {
                            "redundant_index": idx_a["index_name"],
                            "table_name": idx_a["table_name"],
                            "columns": cols_a,
                            "covered_by": idx_b["index_name"],
                            "covering_columns": cols_b,
                            "reason": (
                                "Doublon exact"
                                if is_exact_duplicate
                                else f"Préfixe gauche déjà couvert par '{idx_b['index_name']}'"
                            ),
                            "drop_ddl": drop_ddl,
                        }
                    )
                    break

        return redundant

    @classmethod
    def find_unused_indexes(
        cls,
        index_stats: List[Dict[str, Any]],
        min_size_mb: float = 0.0,
        dialect: str = "postgresql",
    ) -> Dict[str, Any]:
        """
        Identifie les index jamais utilisés (idx_scan == 0, hors clés primaires et UNIQUE)
        à partir des métriques pg_stat_user_indexes.
        """
        unused: List[Dict[str, Any]] = []
        total_reclaimable_bytes = 0

        for stat in index_stats or []:
            if stat.get("is_primary") or stat.get("is_unique"):
                continue
            idx_scan = int(stat.get("idx_scan", 0) or 0)
            size_bytes = int(stat.get("size_bytes", 0) or 0)
            size_mb = round(size_bytes / (1024 * 1024), 2)

            if idx_scan == 0 and size_mb >= min_size_mb:
                idx_name = stat.get("index_name") or stat.get("indexrelname") or "unknown_idx"
                tbl_name = stat.get("table_name") or stat.get("relname") or "unknown_table"
                total_reclaimable_bytes += size_bytes
                drop_ddl = (
                    f"DROP INDEX CONCURRENTLY IF EXISTS {idx_name};"
                    if dialect.lower() == "postgresql"
                    else f"DROP INDEX {idx_name} ON {tbl_name};"
                )
                unused.append(
                    {
                        "index_name": idx_name,
                        "table_name": tbl_name,
                        "idx_scan": idx_scan,
                        "size_mb": size_mb,
                        "drop_ddl": drop_ddl,
                    }
                )

        return {
            "unused_count": len(unused),
            "total_reclaimable_mb": round(total_reclaimable_bytes / (1024 * 1024), 2),
            "unused_indexes": unused,
        }

