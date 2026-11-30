# -*- coding: utf-8 -*-
"""
Banc de Test et de Validation - PARTIE 7 (API REST FASTAPI & CLI DÉVELOPPEUR).
Valide les endpoints REST HTTP (avec TestClient) et les commandes CLI terminal.
"""

import sys
import subprocess
import json
from fastapi.testclient import TestClient
from src.api.server import app

def run_tests():
    print("=" * 70)
    print(" VALIDATION OFFICIELLE : PARTIE 7 (API FASTAPI & INTERFACE CLI)")
    print("=" * 70)

    client = TestClient(app)

    # -------------------------------------------------------------
    # Test 1 : Endpoint Health Check (GET /health)
    # -------------------------------------------------------------
    print("\n[TEST 1] Validation de l'endpoint d'observabilité GET /health...")
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    print(f" -> Réponse : {data}")
    assert data["status"] == "healthy"
    assert "version" in data
    print(" -> Validation Test 1 : OK.")

    # -------------------------------------------------------------
    # Test 2 : Endpoint d'Analyse SQL (POST /api/v1/analyze)
    # -------------------------------------------------------------
    print("\n[TEST 2] Validation de l'audit SQL via POST /api/v1/analyze...")
    payload = {
        "query": "SELECT id, email, nom FROM users WHERE pays = 'France' AND solde > 10000 ORDER BY date_inscr DESC LIMIT 10;",
        "dialect": "postgresql",
        "explain_plan": {
            "Node Type": "Seq Scan",
            "Total Cost": 14500.0,
            "Plan Rows": 120000,
            "Actual Rows": 120000
        }
    }
    resp = client.post("/api/v1/analyze", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    print(f" -> Statut d'analyse : {data['status']}")
    print(f" -> Fingerprint      : {data['fingerprint']}")
    assert data["status"] == "SUCCESS"
    assert data["index_recommendation"]["has_recommendation"] is True
    assert "simulation" in data["index_recommendation"]
    print(f" -> Gain simulé       : +{data['index_recommendation']['simulation']['gain_percent']}%")
    print(" -> Validation Test 2 : OK.")

    # -------------------------------------------------------------
    # Test 3 : Blocage de sécurité API (POST /api/v1/analyze)
    # -------------------------------------------------------------
    print("\n[TEST 3] Blocage d'une commande destructive via l'API...")
    danger_payload = {
        "query": "DROP TABLE users; -- tentative d'attaque",
        "dialect": "postgresql"
    }
    resp = client.post("/api/v1/analyze", json=danger_payload)
    print(f" -> Code HTTP retourné : {resp.status_code} (Attendu : 400 Bad Request)")
    assert resp.status_code == 400
    error_detail = resp.json()["detail"]
    print(f" -> Détail de l'interception : {error_detail}")
    assert error_detail["status"] == "BLOCKED"
    print(" -> Validation Test 3 : OK.")

    # -------------------------------------------------------------
    # Test 4 : Endpoint Text-to-SQL (POST /api/v1/generate/sql)
    # -------------------------------------------------------------
    print("\n[TEST 4] Traduction métier via POST /api/v1/generate/sql...")
    sql_payload = {
        "prompt": "Donne-moi les meilleurs clients par chiffre d'affaires",
        "dialect": "postgresql"
    }
    resp = client.post("/api/v1/generate/sql", json=sql_payload)
    assert resp.status_code == 200
    data = resp.json()
    print(f" -> SQL Reçu :\n{data['generated_sql']}")
    assert data["status"] == "SUCCESS"
    assert "users" in data["tables_involved"]
    assert "LIMIT" in data["generated_sql"]
    print(" -> Validation Test 4 : OK.")

    # -------------------------------------------------------------
    # Test 5 : Endpoint de Simulation What-If (POST /api/v1/simulate)
    # -------------------------------------------------------------
    print("\n[TEST 5] Simulation d'impact via POST /api/v1/simulate...")
    sim_payload = {
        "current_cost": 22000.0,
        "table_rows": 300000,
        "has_equality": True,
        "column_types": ["integer", "varchar", "timestamp"]
    }
    resp = client.post("/api/v1/simulate", json=sim_payload)
    assert resp.status_code == 200
    data = resp.json()
    print(f" -> Gain prédit : +{data['simulation']['gain_percent']}%")
    print(f" -> Empreinte   : {data['estimated_size']['estimated_mb']} Mo")
    assert data["simulation"]["gain_percent"] > 80.0
    print(" -> Validation Test 5 : OK.")

    # -------------------------------------------------------------
    # Test 6 : Validation de l'Interface CLI (Subprocess)
    # -------------------------------------------------------------
    print("\n[TEST 6] Exécution des commandes CLI (Subprocess)...")
    res_cli_help = subprocess.run([sys.executable, "cli.py", "--help"], capture_output=True, text=True)
    assert res_cli_help.returncode == 0
    assert "analyze" in res_cli_help.stdout
    assert "ask" in res_cli_help.stdout
    assert "simulate" in res_cli_help.stdout
    print(" -> CLI --help : OK.")

    res_cli_ask = subprocess.run([sys.executable, "cli.py", "ask", "Quels sont les clients sans commande ?"], capture_output=True, text=True)
    assert res_cli_ask.returncode == 0
    assert "GÉNÉRATION TEXT-TO-SQL" in res_cli_ask.stdout
    print(" -> Commande 'cli.py ask' : OK.")

    res_cli_sim = subprocess.run([sys.executable, "cli.py", "simulate", "--cost", "15000", "--rows", "200000"], capture_output=True, text=True)
    assert res_cli_sim.returncode == 0
    assert "SIMULATION WHAT-IF" in res_cli_sim.stdout
    print(" -> Commande 'cli.py simulate' : OK.")

    print("\n" + "=" * 70)
    print(" TOUS LES TESTS DE LA PARTIE 7 SONT VALIDÉS AVEC SUCCÈS (6/6)")
    print("=" * 70 + "\n")

if __name__ == "__main__":
    run_tests()

