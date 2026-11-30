# -*- coding: utf-8 -*-
"""
Banc de Test - DATA ENGINEERING & SGBD (Hygiène d'Indexation + HypoPG Hybride).
Valide :
1. Règle du préfixe gauche B-Tree dans IndexHygieneAnalyzer & IndexAdvisor.
2. Détection d'index redondants et génération de DROP INDEX CONCURRENTLY.
3. Détection d'index inutilisés (pg_stat_user_indexes, idx_scan == 0) hors PK/UNIQUE.
4. Simulation hybride What-If (HypoPG live simulé avant/après + fallback analytique).
"""

from src.core.advisor import IndexAdvisor
from src.core.index_hygiene import IndexHygieneAnalyzer
from src.simulator.hypopg_simulator import HypoPGSimulator


class MockHypoPGCursor:
    def __init__(self, state):
        self.state = state
        self._result = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params=None):
        sql_l = sql.lower()
        if "pg_extension" in sql_l:
            self._result = (1,)
        elif "hypopg_create_index" in sql_l:
            self.state["hypo_created"] = True
            self._result = (42001, "<42001>btree_orders_status_amount")
        elif "hypopg_reset" in sql_l:
            self.state["hypo_reset"] = True
            self._result = (True,)
        elif "explain (format json)" in sql_l:
            if not self.state["hypo_created"]:
                self._result = ([{"Plan": {"Node Type": "Seq Scan", "Total Cost": 24000.0}}],)
            else:
                self._result = (
                    [
                        {
                            "Plan": {
                                "Node Type": "Index Scan",
                                "Index Name": "<42001>btree_orders_status_amount",
                                "Total Cost": 320.0,
                            }
                        }
                    ],
                )

    def fetchone(self):
        return self._result


class MockHypoPGConnection:
    def __init__(self):
        self.state = {"hypo_created": False, "hypo_reset": False}

    def cursor(self):
        return MockHypoPGCursor(self.state)


def run_tests():
    print("=" * 72)
    print(" VALIDATION : DATA ENGINEERING & SGBD (HYGIÈNE INDEX + HYPOPG HYBRIDE)")
    print("=" * 72)

    existing_ddls = [
        "CREATE INDEX idx_orders_status ON public.orders USING btree (status)",
        "CREATE INDEX idx_orders_status_amount ON public.orders USING btree (status, amount, created_at)",
        "CREATE INDEX idx_orders_amount_status ON public.orders USING btree (amount, status)",
    ]

    # ------------------------------------------------------------------
    # Test 1 : Règle du préfixe gauche B-Tree dans IndexAdvisor
    # ------------------------------------------------------------------
    print("\n[TEST 1] Couverture B-Tree (préfixe gauche) dans IndexAdvisor...")
    rec_covered = IndexAdvisor.recommend_index(
        table_name="orders",
        where_clause="status = 'PAID' AND amount > 100",
        existing_indexes=existing_ddls,
    )
    assert rec_covered["already_indexed"] is True
    assert rec_covered["covering_existing_index"] == "idx_orders_status_amount"

    rec_not_covered = IndexAdvisor.recommend_index(
        table_name="orders",
        where_clause="status = 'PAID' AND amount > 100",
        existing_indexes=["CREATE INDEX idx_wrong_order ON orders (amount, status)"],
    )
    assert rec_not_covered["already_indexed"] is False
    print(" -> Validation Test 1 (Préfixe gauche B-Tree) : OK.")

    # ------------------------------------------------------------------
    # Test 2 : Détection d'index redondants + DROP CONCURRENTLY
    # ------------------------------------------------------------------
    print("\n[TEST 2] Détection d'index redondants...")
    redundant = IndexHygieneAnalyzer.find_redundant_indexes(existing_ddls)
    print(f" -> Index redondants trouvés : {len(redundant)} ({redundant[0]['redundant_index']})")
    assert len(redundant) == 1
    assert redundant[0]["redundant_index"] == "idx_orders_status"
    assert redundant[0]["covered_by"] == "idx_orders_status_amount"
    assert "DROP INDEX CONCURRENTLY IF EXISTS idx_orders_status;" in redundant[0]["drop_ddl"]
    print(" -> Validation Test 2 (Index redondants) : OK.")

    # ------------------------------------------------------------------
    # Test 3 : Détection d'index inutilisés (pg_stat_user_indexes)
    # ------------------------------------------------------------------
    print("\n[TEST 3] Détection d'index inutilisés (idx_scan == 0)...")
    stats = [
        {"table_name": "orders", "index_name": "orders_pkey", "idx_scan": 0, "size_bytes": 10 * 1024 * 1024, "is_primary": True, "is_unique": True},
        {"table_name": "orders", "index_name": "idx_orders_legacy", "idx_scan": 0, "size_bytes": 48 * 1024 * 1024, "is_primary": False, "is_unique": False},
        {"table_name": "orders", "index_name": "idx_orders_active", "idx_scan": 1520, "size_bytes": 32 * 1024 * 1024, "is_primary": False, "is_unique": False},
    ]
    unused_report = IndexHygieneAnalyzer.find_unused_indexes(stats)
    print(f" -> Inutilisés : {unused_report['unused_count']}, récupérable : {unused_report['total_reclaimable_mb']} Mo")
    assert unused_report["unused_count"] == 1
    assert unused_report["unused_indexes"][0]["index_name"] == "idx_orders_legacy"
    assert unused_report["total_reclaimable_mb"] == 48.0
    print(" -> Validation Test 3 (Index inutilisés) : OK.")

    # ------------------------------------------------------------------
    # Test 4 : Simulation Hybride HypoPG (Live avant/après + Fallback analytique)
    # ------------------------------------------------------------------
    print("\n[TEST 4] Simulation Hybride What-If (HypoPG Live & Fallback Analytique)...")
    conn = MockHypoPGConnection()
    live_res = HypoPGSimulator.simulate_hybrid(
        query="SELECT id FROM orders WHERE status = 'PAID' AND amount > 100;",
        ddl="CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_orders_sa ON orders (status, amount);",
        current_cost=24000.0,
        table_rows=200000,
        connection=conn,
    )
    print(f" -> Mode live : {live_res['mode']}, gain={live_res['gain_percent']}%, utilisé={live_res['index_used']}")
    assert live_res["mode"] == "hypopg_live"
    assert live_res["index_used"] is True
    assert live_res["gain_percent"] > 95.0
    assert conn.state["hypo_reset"] is True

    fallback_res = HypoPGSimulator.simulate_hybrid(
        query="SELECT id FROM orders WHERE status = 'PAID';",
        ddl="CREATE INDEX idx_orders_s ON orders (status);",
        current_cost=15000.0,
        table_rows=100000,
        connection=None,
    )
    assert fallback_res["mode"] == "analytical_model"
    assert fallback_res["gain_percent"] >= 80.0
    print(" -> Validation Test 4 (HypoPG Hybride) : OK.")

    print("\n" + "=" * 72)
    print(" TOUS LES TESTS DATA ENGINEERING & SGBD VALIDÉS AVEC SUCCÈS (4/4)")
    print("=" * 72 + "\n")


if __name__ == "__main__":
    run_tests()

