# -*- coding: utf-8 -*-
"""
Démonstrateur Réel sur Base de Données (Partie 4 : Connecteurs & Introspection).
Crée une base SQLite locale avec 50 000 lignes, extrait le schéma, détecte
le scan séquentiel en temps réel, applique l'index recommandé et mesure le gain !
"""

import sqlite3
import time
import os
import random
from src.agent import DBAgent
from src.connectors.sqlite_connector import SQLiteConnector

DB_FILE = "demo_clients.db"

def setup_demo_database():
    """Initialise une table clients avec 50 000 enregistrements réels."""
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)

    print(f"[1/5] Création et peuplement de la base '{DB_FILE}' (50 000 lignes)...")
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    
    cur.execute("""
    CREATE TABLE clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL,
        email TEXT NOT NULL,
        pays TEXT NOT NULL,
        solde REAL NOT NULL,
        date_inscription TEXT NOT NULL
    );
    """)

    noms = ["Dupont", "Martin", "Smith", "Garcia", "Müller", "Rossi", "Bernard", "Petit", "Robert", "Richard"]
    pays_liste = ["France", "Allemagne", "Espagne", "Italie", "Royaume-Uni", "Canada", "Belgique", "Suisse"]

    rows = []
    for i in range(1, 50001):
        nom = random.choice(noms)
        pays = random.choice(pays_liste)
        email = f"user_{i}@{pays.lower().replace('-', '')}.com"
        solde = round(random.uniform(500.0, 85000.0), 2)
        date_inscr = f"202{random.randint(1, 6)}-0{random.randint(1, 9)}-{random.randint(10, 28)}"
        rows.append((nom, email, pays, solde, date_inscr))

    cur.executemany("INSERT INTO clients (nom, email, pays, solde, date_inscription) VALUES (?, ?, ?, ?, ?);", rows)
    conn.commit()
    conn.close()
    print("      -> Base initialisée avec succès.")

def run_live_test():
    setup_demo_database()
    
    # 1. Connexion via le connecteur de l'Agent
    connector = SQLiteConnector(DB_FILE)
    connector.connect()

    # 2. Introspection automatique du schéma
    print("\n[2/5] Introspection automatique du schéma de la base par l'Agent...")
    schema = connector.get_schema_metadata()
    print(f"      -> Tables et colonnes découvertes : {schema}")

    agent = DBAgent(dialect="sqlite", schema_context=schema)

    # 3. Requête métier à analyser
    target_query = "SELECT id, nom, email, solde FROM clients WHERE pays = 'France' AND solde > 45000.0 ORDER BY date_inscription DESC LIMIT 50;"
    print(f"\n[3/5] Exécution et analyse d'une requête lente sans index :")
    print(f"      \"{target_query}\"")

    # Chronométrage AVANT indexation
    t0 = time.perf_counter()
    rows_before = connector.execute_read_only(target_query)
    t_before_ms = (time.perf_counter() - t0) * 1000

    # Récupération du vrai plan d'exécution de la base
    real_explain = connector.get_explain_plan(target_query)
    print(f"      -> Plan réel de la base : {real_explain.get('Raw Plan')}")

    # Passage du plan dans le moteur d'analyse de l'Agent
    analysis = agent.analyze_query(target_query, real_explain)
    
    print("\n[4/5] Diagnostic de l'Agent DBA :")
    print(f"      -> Statut : {analysis['status']}")
    print(f"      -> Score de santé de la requête : {analysis['explain_diagnosis']['health_score']}/100")
    for d in analysis['explain_diagnosis']['diagnostics']:
        print(f"      -> [{d['severity']}] {d['message']}")
        print(f"         Solution : {d['action']}")

    recom = analysis["index_recommendation"]
    print("\n[5/5] Recommandation d'optimisation :")
    print(f"      -> Ordre composite des colonnes : {recom['ordered_columns']}")
    print(f"      -> Script DDL généré : \033[92m{recom['ddl']}\033[0m")

    # Application de l'index sur la base réelle
    print("\n      -> Application de l'index recommandé sur la base...")
    conn = sqlite3.connect(DB_FILE)
    conn.execute(recom['ddl'])
    conn.commit()
    conn.close()

    # Nouveau plan après indexation
    new_explain = connector.get_explain_plan(target_query)
    t1 = time.perf_counter()
    rows_after = connector.execute_read_only(target_query)
    t_after_ms = (time.perf_counter() - t1) * 1000

    print(f"      -> Nouveau plan réel : {new_explain.get('Raw Plan')}")
    print(f"      -> Temps d'exécution AVANT indexation : {t_before_ms:.2f} ms")
    print(f"      -> Temps d'exécution APRÈS indexation : {t_after_ms:.2f} ms")
    gain = ((t_before_ms - t_after_ms) / t_before_ms) * 100 if t_before_ms > 0 else 0
    print(f"      -> \033[92mGAIN DE PERFORMANCE CONSTATÉ : +{gain:.1f}% !\033[0m")

    connector.close()
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)

if __name__ == "__main__":
    run_live_test()

