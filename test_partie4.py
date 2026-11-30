# -*- coding: utf-8 -*-
"""
Banc de Test et de Validation - PARTIE 4
Valide les Connecteurs SGBD en Lecture Seule et le Cache de Schéma avec TTL.
"""

import os
import sqlite3
import time
from src.connectors.sqlite_connector import SQLiteConnector
from src.catalog.cache import SchemaCache
from src.catalog.inspector import SchemaInspector

TEST_DB = "test_partie4.db"

def setup_test_db():
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    
    conn = sqlite3.connect(TEST_DB)
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE users (
        id INTEGER PRIMARY KEY,
        email TEXT UNIQUE,
        full_name TEXT,
        created_at TEXT
    );
    """)
    cur.execute("""
    CREATE TABLE orders (
        id INTEGER PRIMARY KEY,
        user_id INTEGER,
        amount REAL,
        status TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    """)
    cur.execute("INSERT INTO users VALUES (1, 'alice@test.com', 'Alice Dupont', '2026-01-01');")
    cur.execute("INSERT INTO orders VALUES (101, 1, 149.99, 'PAID');")
    conn.commit()
    conn.close()

def run_tests():
    print("=" * 70)
    print(" VALIDATION OFFICIELLE : PARTIE 4 (CONNECTEURS & CACHE DE SCHÉMA)")
    print("=" * 70)

    setup_test_db()
    connector = SQLiteConnector(TEST_DB)
    connector.connect()

    # -------------------------------------------------------------
    # Test 1 : Contrôle de sécurité et forçage de la lecture seule
    # -------------------------------------------------------------
    print("\n[TEST 1] Vérification du verrouillage en Lecture Seule...")
    # Requête de lecture autorisée
    rows = connector.execute_read_only("SELECT id, email FROM users;")
    assert len(rows) == 1, "La lecture légitime a échoué"
    print(" -> Lecture SELECT autorisée : OK.")

    # Tentative d'écriture (INSERT) -> Doit être rejetée
    try:
        connector.execute_read_only("INSERT INTO users VALUES (2, 'bob@test.com', 'Bob', '2026-01-02');")
        print(" -> ÉCHEC : Une requête d'écriture a été acceptée !")
        assert False
    except PermissionError as e:
        print(f" -> Blocage de sécurité réussi : {e}")

    # -------------------------------------------------------------
    # Test 2 : Introspection du catalogue de schéma
    # -------------------------------------------------------------
    print("\n[TEST 2] Introspection du dictionnaire de données...")
    schema = connector.get_schema_metadata()
    print(f" -> Tables et colonnes découvertes : {schema}")
    assert "users" in schema, "Table 'users' non trouvée"
    assert "orders" in schema, "Table 'orders' non trouvée"
    assert "email" in schema["users"], "Colonne 'email' manquante"
    assert "amount" in schema["orders"], "Colonne 'amount' manquante"
    print(" -> Validation des métadonnées du schéma : OK.")

    # -------------------------------------------------------------
    # Test 3 : Cache de métadonnées avec TTL
    # -------------------------------------------------------------
    print("\n[TEST 3] Validation du Cache de Schéma avec TTL...")
    inspector = SchemaInspector(connector=connector, database_id="db_partie4", cache_ttl_seconds=2)
    
    # 1er appel : Doit interroger la base (Cache Miss)
    t0 = time.perf_counter()
    schema_1 = inspector.get_schema()
    t_miss = (time.perf_counter() - t0) * 1000

    # 2eme appel : Doit venir du cache en mémoire (Cache Hit)
    t1 = time.perf_counter()
    schema_2 = inspector.get_schema()
    t_hit = (time.perf_counter() - t1) * 1000

    print(f" -> Appel 1 (Cache Miss) : {t_miss:.4f} ms")
    print(f" -> Appel 2 (Cache Hit)  : {t_hit:.4f} ms")
    assert schema_1 == schema_2
    stats = inspector.cache.stats()
    print(f" -> Statistiques du cache : {stats}")
    assert stats["active_entries"] == 1

    # Attente expiration TTL (2 secondes)
    print(" -> Attente de 2.1s pour tester l'expiration TTL...")
    time.sleep(2.1)
    stats_expired = inspector.cache.stats()
    print(f" -> Après expiration TTL : {stats_expired['active_entries']} entrées actives.")
    assert stats_expired["active_entries"] == 0
    print(" -> Invalidation temporelle TTL : OK.")

    # -------------------------------------------------------------
    # Test 4 : Formatage compact pour Contexte RAG / LLM
    # -------------------------------------------------------------
    print("\n[TEST 4] Génération du résumé compact de schéma pour LLM...")
    compact_summary = inspector.get_compact_schema_summary()
    print(" -> Résumé compact généré :\n" + compact_summary)
    assert "- orders" in compact_summary
    assert "- users" in compact_summary
    print(" -> Formatage compact : OK.")

    # -------------------------------------------------------------
    # Test 5 : Extraction de plan EXPLAIN réel
    # -------------------------------------------------------------
    print("\n[TEST 5] Extraction et normalisation d'un plan EXPLAIN réel...")
    explain_res = connector.get_explain_plan("SELECT * FROM orders WHERE amount > 100.0;")
    print(f" -> Plan extrait et normalisé : {explain_res}")
    assert "Node Type" in explain_res
    assert "Relation Name" in explain_res
    print(" -> Normalisation du plan : OK.")

    connector.close()
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)

    print("\n" + "=" * 70)
    print(" TOUS LES TESTS DE LA PARTIE 4 SONT VALIDÉS AVEC SUCCÈS (5/5)")
    print("=" * 70 + "\n")

if __name__ == "__main__":
    run_tests()

