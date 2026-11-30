# -*- coding: utf-8 -*-
"""
Inspecteur de Schéma Unifié (Schema Inspector).
Combine les connecteurs SGBD et le cache de métadonnées avec TTL.
"""

from typing import Dict, Any, List, Optional
from ..connectors.base import BaseDBConnector
from .cache import SchemaCache

class SchemaInspector:
    """Orchestre l'inspection des tables, colonnes, index et la gestion du cache."""

    def __init__(self, connector: BaseDBConnector, database_id: str = "default_db", cache_ttl_seconds: int = 300):
        self.connector = connector
        self.database_id = database_id
        self.cache = SchemaCache(default_ttl_seconds=cache_ttl_seconds)

    def get_schema(self, force_refresh: bool = False) -> Dict[str, List[str]]:
        """
        Récupère le dictionnaire des tables et colonnes.
        Utilise le cache si disponible pour préserver la base cible.
        """
        if not force_refresh:
            cached = self.cache.get(self.database_id)
            if cached:
                return cached

        # Extraction réelle via le connecteur
        schema = self.connector.get_schema_metadata()
        self.cache.set(self.database_id, schema)
        return schema

    def get_compact_schema_summary(self) -> str:
        """
        Retourne une représentation textuelle concise du schéma,
        optimisée pour être injectée dans un prompt LLM sans gaspiller de tokens.
        Exemple :
        - users (id, email, full_name, created_at)
        - orders (id, customer_id, amount, status)
        """
        schema = self.get_schema()
        lines = []
        for table, cols in sorted(schema.items()):
            col_list = ", ".join(cols[:15])  # Limite pour tables à très nombreuses colonnes
            if len(cols) > 15:
                col_list += f", ... (+{len(cols)-15} colonnes)"
            lines.append(f"- {table} ({col_list})")
        return "\n".join(lines)

    def refresh_cache(self) -> None:
        """Force la réactualisation immédiate du cache."""
        self.get_schema(force_refresh=True)

    def clear_cache(self) -> None:
        """Vide le cache associé."""
        self.cache.invalidate(self.database_id)

