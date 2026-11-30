# -*- coding: utf-8 -*-
"""
Interface de base pour les connecteurs de bases de données.
Définit le contrat strict pour l'interrogation en lecture seule et l'inspection de schéma.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional

class BaseDBConnector(ABC):
    """Classe abstraite pour les connecteurs SGBD en lecture seule."""

    @abstractmethod
    def connect(self) -> None:
        """Établit la connexion au SGBD."""
        pass

    @abstractmethod
    def close(self) -> None:
        """Ferme la connexion proprement."""
        pass

    @abstractmethod
    def get_schema_metadata(self) -> Dict[str, List[str]]:
        """
        Extrait les métadonnées du catalogue (tables et colonnes).
        Retourne un dictionnaire : { 'nom_table': ['col1', 'col2', ...] }
        """
        pass

    @abstractmethod
    def get_explain_plan(self, query: str) -> Any:
        """
        Génère et retourne le plan d'exécution de la requête sans l'exécuter.
        """
        pass

    @abstractmethod
    def execute_read_only(self, query: str, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Exécute une requête en lecture seule avec clause LIMIT stricte de protection.
        """
        pass

