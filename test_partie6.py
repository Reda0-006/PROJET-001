# -*- coding: utf-8 -*-
"""
Banc de Test et de Validation - PARTIE 6 (SIMULATION D'INDEX VIRTUELS & WHAT-IF ENGINE).
Valide le calcul de différentiel de coût, l'estimation d'empreinte disque et l'évaluation de gain.
"""

from src.simulator.hypopg_simulator import HypoPGSimulator
from src.agent import DBAgent

def run_tests():
    print("=" * 70)
    print(" VALIDATION OFFICIELLE : PARTIE 6 (SIMULATION D'INDEX VIRTUELS WHAT-IF)")
    print("=" * 70)

    # -------------------------------------------------------------
    # Test 1 : Calcul mathématique du différentiel de coût
    # -------------------------------------------------------------
    print("\n[TEST 1] Simulation de différentiel de coût (Table Scan -> B-Tree)...")
    initial_cost = 18450.0
    table_rows = 250000
    sim = HypoPGSimulator.simulate_cost_differential(
        current_cost=initial_cost,
        table_rows=table_rows,
        has_equality=True
    )
    print(f" -> Coût initial : {sim['current_cost']:,.1f}")
    print(f" -> Coût simulé  : {sim['simulated_cost']:,.1f}")
    print(f" -> Gain calculé : {sim['gain_percent']}%")
    print(f" -> Facteur      : x{sim['speedup_factor']}")
    print(f" -> Confiance    : {sim['confidence']}")
    assert sim["gain_percent"] >= 80.0
    assert sim["speedup_factor"] >= 5.0
    assert sim["confidence"] == "TRÈS FORTE"
    print(" -> Validation Test 1 : OK.")

    # -------------------------------------------------------------
    # Test 2 : Estimation d'empreinte disque B-Tree
    # -------------------------------------------------------------
    print("\n[TEST 2] Estimation de l'empreinte disque pour 500 000 lignes...")
    size_est = HypoPGSimulator.estimate_index_size(table_rows=500000, column_types=["integer", "varchar", "timestamp"])
    print(f" -> Pages B-Tree estimées : {size_est['total_pages']:,}")
    print(f" -> Taille en Ko          : {size_est['estimated_kb']:,} Ko")
    print(f" -> Taille en Mo          : {size_est['estimated_mb']:,} Mo")
    print(f" -> Évaluation d'impact   : {size_est['impact_assessment']}")
    assert size_est["estimated_mb"] > 0
    assert size_est["total_pages"] > 100
    assert "Mo" in size_est["impact_assessment"]
    print(" -> Validation Test 2 : OK.")

    # -------------------------------------------------------------
    # Test 3 : Intégration de la simulation dans le DBAgent
    # -------------------------------------------------------------
    print("\n[TEST 3] Vérification de l'enrichissement automatique dans DBAgent...")
    agent = DBAgent(dialect="postgresql")
    query = "SELECT id, nom FROM users WHERE email = 'test@corp.com' ORDER BY created_at DESC;"
    fake_explain = {
        "Node Type": "Seq Scan",
        "Total Cost": 12500.0,
        "Actual Rows": 150000,
        "Plan Rows": 150000
    }
    report = agent.analyze_query(query, fake_explain)
    recom = report["index_recommendation"]
    
    assert recom is not None
    assert "simulation" in recom
    assert "estimated_size" in recom
    print(f" -> Gain simulé injecté dans le rapport : {recom['simulation']['gain_percent']}%")
    print(f" -> Taille estimée de l'index            : {recom['estimated_size']['estimated_mb']} Mo")
    assert recom["simulation"]["gain_percent"] > 80.0
    print(" -> Validation Test 3 : OK.")

    # -------------------------------------------------------------
    # Test 4 : Résilience en l'absence de l'extension C HypoPG
    # -------------------------------------------------------------
    print("\n[TEST 4] Test de résilience sans l'extension C compilée...")
    class MockConnWithoutHypoPG:
        def cursor(self):
            class MockCursor:
                def __enter__(self): return self
                def __exit__(self, *args): pass
                def execute(self, q): pass
                def fetchone(self): return None
            return MockCursor()
    
    res_hypo = HypoPGSimulator.simulate_with_hypopg_live(MockConnWithoutHypoPG(), query, "CREATE INDEX ...")
    print(f" -> Résultat d'interrogation sans extension : {res_hypo}")
    assert res_hypo["supported"] is False
    print(" -> Détection gracieuse d'absence : OK.")

    # -------------------------------------------------------------
    # Test 5 : Cohérence des métriques de gain
    # -------------------------------------------------------------
    print("\n[TEST 5] Validation de la borne supérieure des gains...")
    sim_cap = HypoPGSimulator.simulate_cost_differential(current_cost=100000.0, table_rows=1000000)
    assert sim_cap["gain_percent"] <= 99.9
    assert sim_cap["gain_percent"] > 0
    print(" -> Bornes respectées : OK.")

    print("\n" + "=" * 70)
    print(" TOUS LES TESTS DE LA PARTIE 6 SONT VALIDÉS AVEC SUCCÈS (5/5)")
    print("=" * 70 + "\n")

if __name__ == "__main__":
    run_tests()

