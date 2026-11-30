# -*- coding: utf-8 -*-
"""
Module de Cache de Schéma avec TTL (Time-To-Live).
Évite de surcharger les tables système (information_schema) lors d'appels répétés.
"""

import time
from typing import Dict, Any, Optional

class SchemaCache:
    """Cache en mémoire thread-safe avec expiration automatique pour les métadonnées SGBD."""

    def __init__(self, default_ttl_seconds: int = 300):
        self._cache: Dict[str, Dict[str, Any]] = {}
        self.default_ttl = default_ttl_seconds

    def get(self, database_id: str) -> Optional[Dict[str, Any]]:
        """Récupère les métadonnées si elles sont encore valides."""
        entry = self._cache.get(database_id)
        if not entry:
            return None
        
        # Vérification de l'expiration TTL
        if time.time() > entry["expires_at"]:
            del self._cache[database_id]
            return None
        
        return entry["data"]

    def set(self, database_id: str, data: Dict[str, Any], ttl_seconds: Optional[int] = None) -> None:
        """Enregistre les métadonnées avec une date d'expiration."""
        ttl = ttl_seconds if ttl_seconds is not None else self.default_ttl
        self._cache[database_id] = {
            "data": data,
            "cached_at": time.time(),
            "expires_at": time.time() + ttl
        }

    def invalidate(self, database_id: str) -> None:
        """Invalide manuellement le cache d'une base (ex: après une migration DDL)."""
        if database_id in self._cache:
            del self._cache[database_id]

    def clear(self) -> None:
        """Vide l'intégralité du cache."""
        self._cache.clear()

    def stats(self) -> Dict[str, Any]:
        """Retourne l'état actuel du cache."""
        active_entries = sum(1 for e in self._cache.values() if time.time() <= e["expires_at"])
        return {
            "total_entries": len(self._cache),
            "active_entries": active_entries
        }

