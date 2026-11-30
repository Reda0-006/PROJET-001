# -*- coding: utf-8 -*-
"""
Banc de Mesure et Benchmark Réel (Performance Empirique).
Mesure les temps d'exécution réels (en millisecondes) sur une base de 100 000 lignes
AVANT et APRÈS application des index composites recommandés par l'Agent DBA.
"""

import sqlite3
import time
import os
import random
from src.agent import DBAgent
from src.connectors.sqlite_connector import SQLiteConnector

DB_BENCHMARK = "benchmark_data.db"

def setup_benchmark_database(row_count: int = 100000):
    """Crée une base de données de test réaliste avec 100 000 enregistrements."""
    if os.path.exists(DB_BENCHMARK):
        os.remove(DB_BENCHMARK)

    print(f"\n[1/4] Génération et peuplement de '{DB_BENCHMARK}' ({row_count:,} lignes)...")
    conn = sqlite3.connect(DB_BENCHMARK)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        pays TEXT NOT NULL,
        categorie TEXT NOT NULL,
        montant REAL NOT NULL,
        statut TEXT NOT NULL,
        date_creation TEXT NOT NULL
    );
    """)

    pays_list = ["France", "Allemagne", "Espagne", "Italie", "Belgique", "Suisse", "Royaume-Uni", "Canada"]
    cat_list = ["Tech", "Mode", "Alimentation", "Voyage", "Maison", "Services"]
    statut_list = ["PAID", "PENDING", "CANCELLED", "REFUNDED"]

    batch_size = 10000
    rows = []
    t0 = time.time()
    for i in range(1, row_count + 1):
        uid = random.randint(1, 5000)
        p = random.choice(pays_list)
        c = random.choice(cat_list)
        m = round(random.uniform(5.0, 3500.0), 2)
        s = random.choice(statut_list)
        d = f"202{random.randint(1, 6)}-0{random.randint(1, 9)}-{random.randint(10, 28)}"
        rows.append((uid, p, c, m, s, d))

        if len(rows) >= batch_size:
            cur.executemany("INSERT INTO transactions (user_id, pays, categorie, montant, statut, date_creation) VALUES (?, ?, ?, ?, ?, ?);", rows)
            rows = []

    if rows:
        cur.executemany("INSERT INTO transactions (user_id, pays, categorie, montant, statut, date_creation) VALUES (?, ?, ?, ?, ?, ?);", rows)

    conn.commit()
    conn.close()
    print(f"      ✔ Base initialisée en {time.time() - t0:.2f} secondes.")

def run_benchmark():
    setup_benchmark_database(100000)

    connector = SQLiteConnector(DB_BENCHMARK)
    connector.connect()
    schema = connector.get_schema_metadata()
    agent = DBAgent(dialect="sqlite", schema_context=schema)

    queries = [
        (
            "Filtre Égalité + Plage (WHERE pays = 'France' AND montant > 1500)",
            "SELECT id, user_id, montant FROM transactions WHERE pays = 'France' AND montant > 1500.0 ORDER BY date_creation DESC LIMIT 50;"
        ),
        (
            "Filtre Multi-Colonnes (pays, statut, catégorie)",
            "SELECT id, user_id, montant FROM transactions WHERE pays = 'Allemagne' AND statut = 'PAID' AND categorie = 'Tech' LIMIT 50;"
        ),
        (
            "Filtre avec Tri Massif (statut = 'PAID' ORDER BY montant DESC)",
            "SELECT id, user_id, montant, date_creation FROM transactions WHERE statut = 'PAID' ORDER BY montant DESC LIMIT 20;"
        )
    ]

    print("\n[2/4] Exécution du Benchmark de Performance Comparatif...")
    results = []

    conn = sqlite3.connect(DB_BENCHMARK)

    for idx, (title, sql) in enumerate(queries, 1):
        print(f"\n▶ Test {idx} : {title}")

        # 1. Mesure AVANT indexation (Moyenne sur 3 passes)
        times_before = []
        for _ in range(3):
            t_start = time.perf_counter()
            conn.execute(sql).fetchall()
            times_before.append((time.perf_counter() - t_start) * 1000)
        avg_before = sum(times_before) / len(times_before)

        # 2. Analyse par l'Agent DBA et obtention de la recommandation
        explain_plan = connector.get_explain_plan(sql)
        analysis = agent.analyze_query(sql, explain_plan)
        recom = analysis.get("index_recommendation")

        if not recom or not recom.get("has_recommendation"):
            print("   ⚠️  Aucun index recommandé.")
            continue

        ddl = recom["ddl"]
        print(f"   -> DDL Recommandé : {ddl}")

        # 3. Application de l'index
        t_idx_start = time.perf_counter()
        conn.execute(ddl)
        conn.commit()
        t_index_build = (time.perf_counter() - t_idx_start) * 1000

        # 4. Mesure APRÈS indexation (Moyenne sur 3 passes)
        times_after = []
        for _ in range(3):
            t_start = time.perf_counter()
            conn.execute(sql).fetchall()
            times_after.append((time.perf_counter() - t_start) * 1000)
        avg_after = sum(times_after) / len(times_after)

        gain_pct = ((avg_before - avg_after) / avg_before) * 100
        speedup = avg_before / max(avg_after, 0.001)

        results.append({
            "test": title,
            "before_ms": avg_before,
            "after_ms": avg_after,
            "gain_pct": gain_pct,
            "speedup": speedup,
            "index_build_ms": t_index_build
        })

        print(f"   -> Temps Avant : {avg_before:.2f} ms")
        print(f"   -> Temps Après : {avg_after:.2f} ms (\033[92m+{gain_pct:.1f}%\033[0m, x{speedup:.1f})")

    conn.close()

    # Nettoyage
    if os.path.exists(DB_BENCHMARK):
        os.remove(DB_BENCHMARK)

    # Affichage du rapport récapitulatif
    print("\n" + "=" * 80)
    print(" 📊 TABLEAU RÉCAPITULATIF DU BENCHMARK EMPIRIQUE (100 000 LIGNES)")
    print("=" * 80)
    print(f"{'Scénario de Requête':<42} | {'Avant':>9} | {'Après':>9} | {'Gain (%)':>9} | {'Vitesse':>8}")
    print("-" * 80)
    for r in results:
        print(f"{r['test'][:42]:<42} | {r['before_ms']:>6.2f} ms | {r['after_ms']:>6.2f} ms | \033[92m+{r['gain_pct']:>6.1f}%\033[0m | x{r['speedup']:>6.1f}")
    print("=" * 80 + "\n")

if __name__ == "__main__":
    run_benchmark()

