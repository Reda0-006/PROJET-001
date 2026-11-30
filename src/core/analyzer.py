# -*- coding: utf-8 -*-
"""
Module d'Analyse des Plans d'Exécution (EXPLAIN)
Détection des anti-patterns de performance et évaluation de la gravité.
"""

from typing import Dict, Any, List, Optional
import re

class ExplainAnalyzer:
    """Analyse les plans d'exécution PostgreSQL/MySQL et détecte les goulots d'étranglement."""

    @classmethod
    def analyze_plan(cls, plan_data: Any, sql_query: str = "") -> Dict[str, Any]:
        """
        Traite un plan d'exécution (JSON PostgreSQL ou Dictionnaire normalisé)
        et génère un rapport de diagnostic complet.
        """
        diagnostics = []
        highest_cost = 0.0
        scanned_relations = []

        # Support format PostgreSQL JSON: [ {"Plan": { ... }} ]
        root_node = plan_data
        if isinstance(plan_data, list) and len(plan_data) > 0:
            root_node = plan_data[0].get("Plan", plan_data[0])
        elif isinstance(plan_data, dict) and "Plan" in plan_data:
            root_node = plan_data["Plan"]

        cls._traverse_node(root_node, diagnostics, scanned_relations)

        # Vérification complémentaire sur la syntaxe SQL (SELECT *)
        if re.search(r"\bSELECT\s+\*\b", sql_query, re.IGNORECASE):
            diagnostics.append({
                "severity": "WARNING",
                "code": "WARN_SELECT_ALL",
                "component": "Projection",
                "message": "Utilisation de 'SELECT *' : risque de surconsommation I/O et mémoire réseau. Privilégier les colonnes explicites.",
                "action": "Restreindre la projection aux seules colonnes exploitées par l'application."
            })

        if isinstance(root_node, dict):
            highest_cost = root_node.get("Total Cost", 0.0)

        # Calcul d'un score de santé global (0 = critique, 100 = optimal)
        health_score = 100
        for d in diagnostics:
            if d["severity"] == "CRITICAL":
                health_score -= 35
            elif d["severity"] == "WARNING":
                health_score -= 15
            elif d["severity"] == "INFO":
                health_score -= 5
        health_score = max(0, health_score)

        return {
            "health_score": health_score,
            "total_estimated_cost": highest_cost,
            "scanned_relations": list(set(scanned_relations)),
            "issues_count": len(diagnostics),
            "diagnostics": diagnostics
        }

    @classmethod
    def _traverse_node(cls, node: Dict[str, Any], diagnostics: List[Dict[str, Any]], scanned_relations: List[str]):
        if not isinstance(node, dict):
            return

        node_type = node.get("Node Type", "")
        relation_name = node.get("Relation Name", "")
        if relation_name:
            scanned_relations.append(relation_name)

        total_cost = node.get("Total Cost", 0.0)
        actual_rows = node.get("Actual Rows", node.get("Plan Rows", 0))
        estimated_rows = node.get("Plan Rows", 0)
        filter_expr = node.get("Filter", "")

        # 1. Détection de Sequential Scan coûteux
        if node_type in ["Seq Scan", "ALL", "TABLE SCAN"]:
            if actual_rows > 1000 or total_cost > 1000.0:
                diagnostics.append({
                    "severity": "CRITICAL",
                    "code": "WARN_SEQ_SCAN",
                    "component": f"Relation: {relation_name}",
                    "message": f"Balayage séquentiel intégral (Full Table Scan) sur la table '{relation_name}' (~{actual_rows:,} lignes lues, coût: {total_cost:,.1f}).",
                    "filter_clause": filter_expr,
                    "action": f"Ajouter un index B-Tree sur les colonnes filtrées : {filter_expr or 'clause WHERE associée'}."
                })
            else:
                diagnostics.append({
                    "severity": "INFO",
                    "code": "INFO_SEQ_SCAN_SMALL",
                    "component": f"Relation: {relation_name}",
                    "message": f"Scan séquentiel tolérable car la table '{relation_name}' est de faible volume (~{actual_rows} lignes).",
                    "action": "Surveiller si la table est amenée à grossir rapidement."
                })

        # 2. Détection de déversement de tri sur disque (Sort Spill)
        sort_method = node.get("Sort Method", "")
        if "external merge" in sort_method.lower() or "disk" in sort_method.lower():
            space_used = node.get("Sort Space Used", 0)
            diagnostics.append({
                "severity": "CRITICAL",
                "code": "WARN_SORT_SPILL_DISK",
                "component": "Sort Node",
                "message": f"Le tri a saturé la mémoire allouée et s'est déversé sur le disque ({space_used} kB consommés sur disque).",
                "action": "Créer un index supportant l'ORDER BY ou augmenter temporairement la variable 'work_mem'."
            })

        # 3. Détection de divergence de cardinalité (Stats obsolètes)
        if actual_rows > 0 and estimated_rows > 0:
            ratio = actual_rows / estimated_rows
            if ratio > 50.0 or ratio < 0.02:
                diagnostics.append({
                    "severity": "WARNING",
                    "code": "WARN_OUTDATED_STATS",
                    "component": f"Planificateur ({relation_name or node_type})",
                    "message": f"Écart majeur entre lignes estimées ({estimated_rows}) et réelles ({actual_rows}). Ratio: x{ratio:.1f}.",
                    "action": f"Exécuter 'ANALYZE {relation_name or ''}' pour actualiser les statistiques du planificateur."
                })

        # 4. Détection de Nested Loop à forte cardinalité
        if node_type == "Nested Loop" and actual_rows > 50000:
            diagnostics.append({
                "severity": "WARNING",
                "code": "WARN_NESTED_LOOP_HEAVY",
                "component": "Join Node",
                "message": f"Boucle imbriquée sur un volume massif ({actual_rows:,} lignes traitées). Risque de latence exponentielle.",
                "action": "Vérifier la présence d'un index sur la clé de jointure ou inciter à un Hash Join."
            })

        # Descente récursive dans les plans enfants
        for child in node.get("Plans", []):
            cls._traverse_node(child, diagnostics, scanned_relations)

