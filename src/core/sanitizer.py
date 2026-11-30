# -*- coding: utf-8 -*-
"""
Module de Sanitisation PII et Sécurité SQL
Obfuscation des constantes, calcul du fingerprint et vérification de sécurité.
"""

import re
import hashlib
from typing import Tuple, Dict, Any, List

class SQLSanitizer:
    """Nettoie et anonymise les requêtes SQL avant transmission ou analyse."""

    DANGEROUS_PATTERNS = [
        (re.compile(r"\bDROP\s+(TABLE|DATABASE|SCHEMA|VIEW)\b", re.IGNORECASE), "DROP_STATEMENT"),
        (re.compile(r"\bTRUNCATE\s+(TABLE)?\b", re.IGNORECASE), "TRUNCATE_STATEMENT"),
        (re.compile(r"\bALTER\s+TABLE\s+.*\bDROP\b", re.IGNORECASE), "ALTER_DROP_COLUMN"),
        (re.compile(r"\bDELETE\s+FROM\s+\w+\s*(;|$)", re.IGNORECASE), "UNFILTERED_DELETE"),
    ]

    STRING_LITERAL_REGEX = re.compile(r"'(?:''|[^'])*'")
    NUMERIC_LITERAL_REGEX = re.compile(r"\b\d+(?:\.\d+)?\b")
    UUID_REGEX = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")

    @classmethod
    def check_safety(cls, query: str) -> Tuple[bool, List[str]]:
        """
        Vérifie qu'une requête ne contient pas d'instructions destructives
        ou non sécurisées en environnement de production.
        """
        warnings = []
        for pattern, code in cls.DANGEROUS_PATTERNS:
            if pattern.search(query):
                warnings.append(code)
        
        # Détection d'UPDATE sans clause WHERE
        if re.search(r"\bUPDATE\s+\w+\s+SET\b", query, re.IGNORECASE) and not re.search(r"\bWHERE\b", query, re.IGNORECASE):
            warnings.append("UNFILTERED_UPDATE")
        
        is_safe = len(warnings) == 0
        return is_safe, warnings

    @classmethod
    def sanitize(cls, query: str) -> Tuple[str, Dict[str, Any], str]:
        """
        Remplace toutes les constantes littérales par des paramètres nommés (:val_str_X, :val_num_X).
        Retourne : (requête_sanitisée, dictionnaire_paramètres, fingerprint)
        """
        params = {}
        str_count = 0
        num_count = 0

        # 1. Remplacement des UUIDs
        def replace_uuid(match):
            nonlocal str_count
            str_count += 1
            param_key = f":val_uuid_{str_count}"
            params[param_key] = match.group(0)
            return param_key

        cleaned = cls.UUID_REGEX.sub(replace_uuid, query)

        # 2. Remplacement des littéraux de chaînes
        def replace_str(match):
            nonlocal str_count
            str_count += 1
            param_key = f":val_str_{str_count}"
            params[param_key] = match.group(0)
            return param_key

        cleaned = cls.STRING_LITERAL_REGEX.sub(replace_str, cleaned)

        # 3. Remplacement des nombres (sauf dans LIMIT/OFFSET)
        def replace_num(match):
            nonlocal num_count
            num_count += 1
            param_key = f":val_num_{num_count}"
            params[param_key] = match.group(0)
            return param_key

        # Protection des mots-clés comme LIMIT 10 pour garder la sémantique
        parts = re.split(r"(\bLIMIT\s+\d+|\bOFFSET\s+\d+)", cleaned, flags=re.IGNORECASE)
        for i in range(len(parts)):
            if not re.match(r"^(LIMIT|OFFSET)", parts[i].strip(), re.IGNORECASE):
                parts[i] = cls.NUMERIC_LITERAL_REGEX.sub(replace_num, parts[i])
        
        sanitized_query = "".join(parts)

        # Normalisation des espaces pour calcul du fingerprint
        normalized_for_hash = re.sub(r"\s+", " ", sanitized_query).strip().upper()
        fingerprint = hashlib.sha256(normalized_for_hash.encode("utf-8")).hexdigest()[:16]

        return sanitized_query, params, fingerprint
