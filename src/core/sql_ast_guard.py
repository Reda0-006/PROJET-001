# -*- coding: utf-8 -*-
"""
Garde-fou AST SQL basé sur sqlglot (IA Générative & Sécurité Zero-Hallucination).
Remplace les validations par regex par une analyse syntaxique complète (AST) :
- Garantie stricte de lecture seule (un seul statement SELECT, support des CTE WITH).
- Détection des hallucinations de tables ET de colonnes contre le schéma réel.
- Résolution des alias de tables, des CTE et des alias de projection.
"""

from typing import Dict, Any, List, Set, Optional
import sqlglot
from sqlglot import exp


class SQLASTGuard:
    """Validateur AST SQL anti-hallucination et lecture seule stricte."""

    DIALECT_MAP = {
        "postgresql": "postgres",
        "postgres": "postgres",
        "mysql": "mysql",
        "sqlite": "sqlite",
    }

    FORBIDDEN_EXPRESSIONS = tuple(
        getattr(exp, name)
        for name in (
            "Drop",
            "Delete",
            "Update",
            "Insert",
            "Alter",
            "TruncateTable",
            "Create",
            "Grant",
            "Revoke",
            "Merge",
            "Command",
            "Copy",
            "LoadData",
        )
        if getattr(exp, name, None) is not None
    )

    @classmethod
    def _normalize_dialect(cls, dialect: str) -> str:
        return cls.DIALECT_MAP.get((dialect or "postgresql").lower(), "postgres")

    @classmethod
    def validate(
        cls,
        sql: str,
        schema: Dict[str, List[str]],
        dialect: str = "postgresql",
    ) -> Dict[str, Any]:
        """
        Parse et valide une requête SQL via son AST sqlglot.

        Retourne un dictionnaire compatible avec TextToSQLGenerator._validate_sql :
        {
            "is_safe": bool,
            "errors": List[str],
            "referenced_tables": List[str],
            "referenced_columns": List[str],
            "ast_valid": bool,
            "has_cte": bool,
            "statement_type": str,
        }
        """
        errors: List[str] = []
        referenced_tables: Set[str] = set()
        referenced_columns: Set[str] = set()

        if not sql or not sql.strip():
            return {
                "is_safe": False,
                "errors": ["Requête SQL vide."],
                "referenced_tables": [],
                "referenced_columns": [],
                "ast_valid": False,
                "has_cte": False,
                "statement_type": "EMPTY",
            }

        sqlglot_dialect = cls._normalize_dialect(dialect)

        try:
            statements = [s for s in sqlglot.parse(sql, read=sqlglot_dialect) if s is not None]
        except sqlglot.errors.ParseError as exc:
            return {
                "is_safe": False,
                "errors": [f"Erreur de syntaxe SQL (AST) : {exc}"],
                "referenced_tables": [],
                "referenced_columns": [],
                "ast_valid": False,
                "has_cte": False,
                "statement_type": "PARSE_ERROR",
            }

        if len(statements) == 0:
            return {
                "is_safe": False,
                "errors": ["Aucune instruction SQL valide détectée."],
                "referenced_tables": [],
                "referenced_columns": [],
                "ast_valid": False,
                "has_cte": False,
                "statement_type": "EMPTY",
            }

        if len(statements) > 1:
            errors.append(
                f"Exécution multi-requêtes interdite ({len(statements)} instructions détectées)."
            )

        tree = statements[0]
        statement_type = type(tree).__name__.upper()

        # 1. Lecture seule stricte : racine SELECT ou UNION/INTERSECT/EXCEPT de SELECT
        allowed_roots = (exp.Select, exp.Union, exp.Intersect, exp.Except)
        if not isinstance(tree, allowed_roots):
            errors.append(
                f"Instruction interdite ({statement_type}) : seules les requêtes SELECT en lecture seule sont autorisées."
            )

        # Recherche récursive de tout nœud destructif / écriture (ex: dans une CTE)
        for forbidden_cls in cls.FORBIDDEN_EXPRESSIONS:
            if tree.find(forbidden_cls) is not None:
                errors.append(
                    f"Opération d'écriture ou DDL interdite détectée dans l'AST : {forbidden_cls.__name__.upper()}."
                )

        # Normalisation du schéma en minuscules
        normalized_schema: Dict[str, Set[str]] = {
            tbl.lower(): {col.lower() for col in cols}
            for tbl, cols in schema.items()
        }

        # 2. Collecte des CTE (ex: WITH top_clients AS (...)) pour ne pas les traiter comme tables hallucinées
        cte_names: Set[str] = set()
        for cte in tree.find_all(exp.CTE):
            if cte.alias:
                cte_names.add(cte.alias.lower())

        # 3. Collecte des tables et résolution des alias (FROM users u -> alias_map["u"] = "users")
        alias_map: Dict[str, str] = {}
        for table in tree.find_all(exp.Table):
            tbl_name = (table.name or "").lower()
            if not tbl_name:
                continue
            if tbl_name in cte_names:
                if table.alias:
                    cte_names.add(table.alias.lower())
                continue
            referenced_tables.add(tbl_name)
            if tbl_name not in normalized_schema:
                errors.append(
                    f"Table hallucinante détectée (absente du schéma) : '{tbl_name}'"
                )
            else:
                alias_map[tbl_name] = tbl_name
                if table.alias:
                    alias_map[table.alias.lower()] = tbl_name

        # 4. Collecte des alias de projection (SELECT SUM(amount) AS total ...) pour ORDER BY / GROUP BY
        select_aliases: Set[str] = set()
        for alias_node in tree.find_all(exp.Alias):
            if alias_node.alias:
                select_aliases.add(alias_node.alias.lower())

        # 5. Vérification anti-hallucination des colonnes
        valid_tables_in_query = [t for t in referenced_tables if t in normalized_schema]
        all_valid_columns_in_query: Set[str] = set()
        for t in valid_tables_in_query:
            all_valid_columns_in_query.update(normalized_schema[t])

        for col in tree.find_all(exp.Column):
            col_name = (col.name or "").lower()
            if not col_name or col_name == "*":
                continue
            referenced_columns.add(col_name)

            # Ignorer les alias définis dans SELECT (ex: ORDER BY total_chiffre_affaires DESC)
            if not col.table and col_name in select_aliases:
                continue

            qualifier = (col.table or "").lower()
            if qualifier:
                # Si le préfixe est une CTE, on ne peut pas valider statiquement ses colonnes projetées
                if qualifier in cte_names:
                    continue
                resolved_table = alias_map.get(qualifier)
                if resolved_table is None:
                    # Table déjà signalée si hallucinée, sinon alias inconnu
                    if qualifier not in referenced_tables:
                        errors.append(
                            f"Alias ou table inconnu pour la colonne '{qualifier}.{col_name}'."
                        )
                elif col_name not in normalized_schema[resolved_table]:
                    errors.append(
                        f"Colonne hallucinante détectée : '{col_name}' n'existe pas dans la table '{resolved_table}'."
                    )
            else:
                # Colonne non qualifiée : doit appartenir à au moins une table valide de la requête
                if valid_tables_in_query and not cte_names and col_name not in all_valid_columns_in_query:
                    errors.append(
                        f"Colonne hallucinante détectée : '{col_name}' absente des tables {sorted(valid_tables_in_query)}."
                    )

        return {
            "is_safe": len(errors) == 0,
            "errors": errors,
            "referenced_tables": sorted(referenced_tables),
            "referenced_columns": sorted(referenced_columns),
            "ast_valid": True,
            "has_cte": len(cte_names) > 0,
            "statement_type": statement_type,
        }
