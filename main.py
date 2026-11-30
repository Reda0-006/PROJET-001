# -*- coding: utf-8 -*-
"""
Point d'entrée principal et démonstrateur de l'Agent DBA.
Exécute le banc d'essai complet des fonctionnalités définies dans le cahier des charges.
"""

import json
from src.agent import DBAgent

def print_separator(title: str):
    print("\n" + "=" * 70)
    print(f" {title.upper()}")
    print("=" * 70)

def run_demonstration():
    agent = DBAgent(dialect="postgresql")
    
    # -------------------------------------------------------------
    # CAS 1 : Sanitisation PII et Analyse d'une Requête Critique
    # -------------------------------------------------------------
    print_separator("Cas 1 : Ingestion, Sanitisation PII & Recommandation d'Index")
    sample_slow_query = """
    SELECT id, email, full_name, solde_compte 
    FROM clients 
    WHERE pays = 'France' 
      AND solde_compte >= 25000 
    ORDER BY date_inscription DESC 
    LIMIT 20;
    """
    print(f"[REQUÊTE BRUTE SOUMISE] :\n{sample_slow_query.strip()}\n")
    
    # Simulation d'un plan EXPLAIN PostgreSQL JSON avec Seq Scan sur 250 000 lignes
    sample_explain_plan = {
        "Plan": {
            "Node Type": "Seq Scan",
            "Relation Name": "clients",
            "Total Cost": 19450.8,
            "Plan Rows": 248000,
            "Actual Rows": 248000,
            "Filter": "(pays = 'France'::text AND solde_compte >= 25000)"
        }
    }

    report = agent.analyze_query(sample_slow_query, sample_explain_plan)
    
    print(f"-> Statut de l'Agent     : {report['status']}")
    print(f"-> Query Fingerprint     : {report['fingerprint']}")
    print(f"-> Requête Sanitisée     :\n   {report['sanitized_sql'].strip()}")
    print(f"-> Paramètres masqués    : {report['extracted_parameters_count']} valeurs sensibles obfusquées.")
    
    # Affichage du diagnostic EXPLAIN
    explain = report["explain_diagnosis"]
    print(f"\n[DIAGNOSTIC EXPLAIN]")
    print(f"-> Score de Santé        : {explain['health_score']}/100")
    print(f"-> Coût Estimé           : {explain['total_estimated_cost']:,.1f}")
    for issue in explain["diagnostics"]:
        print(f"   [{issue['severity']}] {issue['message']}")
        print(f"   Action DBA : {issue['action']}")

    # Affichage de la recommandation d'index
    idx = report["index_recommendation"]
    if idx and idx["has_recommendation"]:
        print(f"\n[RECOMMANDATION D'INDEXATION INTELLIGENTE]")
        print(f"-> Table Cible           : {idx['table']}")
        print(f"-> Ordre des clés        : {idx['ordered_columns']} (Égalités d'abord -> Plages -> Tris)")
        print(f"-> DDL Non-Bloquant      : \n   \033[92m{idx['ddl']}\033[0m")
        print(f"-> Note de Prudence      : {idx['safety_note']}")

    # -------------------------------------------------------------
    # CAS 2 : Garde-fous de Sécurité (Rejet de requêtes destructives)
    # -------------------------------------------------------------
    print_separator("Cas 2 : Garde-fous de Sécurité & Détection de Danger")
    dangerous_query = "DELETE FROM clients; -- tentative de suppression non filtrée"
    print(f"[REQUÊTE DANGEREUSE SOUMISE] : {dangerous_query}")
    
    danger_report = agent.analyze_query(dangerous_query)
    print(f"-> Résultat : \033[91m{danger_report['status']}\033[0m")
    print(f"-> Message  : {danger_report['message']}")
    print(f"-> Motifs   : {danger_report['reasons']}")

    # -------------------------------------------------------------
    # CAS 3 : Traduction Métier en SQL (Text-to-SQL Ancré Schéma)
    # -------------------------------------------------------------
    print_separator("Cas 3 : Génération Text-to-SQL Sécurisée")
    business_question = "Donne-moi les 10 meilleurs clients par chiffre d'affaires total dépensé"
    print(f"[QUESTION MÉTIER] : \"{business_question}\"")
    
    sql_generation = agent.ask(business_question)
    print(f"\n-> SQL Généré :\n\033[94m{sql_generation['generated_sql']}\033[0m")
    print(f"-> Tables Utilisées : {sql_generation['tables_involved']}")
    print(f"-> Garde-fous       : Read-Only={sql_generation['safety_checks']['is_read_only']}, LIMIT présent={sql_generation['safety_checks']['has_limit_guard']}")

    print("\n" + "=" * 70)
    print(" BANC D'ESSAI TERMINÉ AVEC SUCCÈS")
    print("=" * 70 + "\n")

if __name__ == "__main__":
    run_demonstration()

