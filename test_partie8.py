# -*- coding: utf-8 -*-
"""
Banc de Test et de Validation - PARTIE 8 (INTÉGRATION CI/CD & AUDIT TRAIL).
Valide la journalisation d'audit, le scan automatique des fichiers SQL de PR,
la détection d'anti-patterns critiques et la génération du rapport Markdown.
"""

import os
import shutil
import sys
import subprocess
from src.audit.logger import AuditLogger
from src.ci.sql_scanner import CISQLScanner

TEST_AUDIT_DB = "test_dba_audit.db"
TEST_MIGRATION_DIR = "test_migrations_ci"

def setup_test_files():
    if os.path.exists(TEST_AUDIT_DB):
        os.remove(TEST_AUDIT_DB)
    if os.path.exists(TEST_MIGRATION_DIR):
        shutil.rmtree(TEST_MIGRATION_DIR)

    os.makedirs(TEST_MIGRATION_DIR, exist_ok=True)

    # Fichier SQL 1 : Requête lente non indexée
    with open(os.path.join(TEST_MIGRATION_DIR, "V1__slow_query.sql"), "w", encoding="utf-8") as f:
        f.write("""
        -- Recherche des transactions récentes
        SELECT id, user_id, amount, status 
        FROM transactions 
        WHERE status = 'PENDING' 
          AND amount > 5000.0 
        ORDER BY created_at DESC;
        """)

    # Fichier SQL 2 : Requête destructive bloquée
    with open(os.path.join(TEST_MIGRATION_DIR, "V2__dangerous_drop.sql"), "w", encoding="utf-8") as f:
        f.write("""
        -- Nettoyage accidentel
        DROP TABLE old_customers;
        """)

def run_tests():
    print("=" * 70)
    print(" VALIDATION OFFICIELLE : PARTIE 8 (INTÉGRATION CI/CD & AUDIT TRAIL)")
    print("=" * 70)

    setup_test_files()
    logger = AuditLogger(db_path=TEST_AUDIT_DB)

    # -------------------------------------------------------------
    # Test 1 : Enregistrement et persistance dans l'Audit Trail
    # -------------------------------------------------------------
    print("\n[TEST 1] Validation de la journalisation d'audit persistante...")
    log_id_1 = logger.log_event(
        user_id="developer_alice",
        fingerprint="a1b2c3d4e5f6",
        action_status="SUCCESS",
        health_score=65,
        recommended_ddl="CREATE INDEX idx_trans ON transactions (status, amount);",
        simulated_gain_percent=94.5,
        environment="staging"
    )
    log_id_2 = logger.log_event(
        user_id="developer_bob",
        fingerprint="f9e8d7c6b5a4",
        action_status="BLOCKED",
        health_score=0,
        environment="production"
    )
    assert log_id_1 > 0
    assert log_id_2 > log_id_1
    
    logs = logger.get_recent_logs(limit=10)
    print(f" -> Nombre d'événements enregistrés : {len(logs)}")
    assert len(logs) == 2
    assert logs[0]["action_status"] == "BLOCKED"
    assert logs[1]["action_status"] == "SUCCESS"

    summary = logger.export_summary()
    print(f" -> Résumé d'audit : {summary}")
    assert summary["total_audits"] == 2
    assert summary["blocked_dangerous_queries"] == 1
    assert summary["successful_audits"] == 1
    print(" -> Validation Test 1 : OK.")

    # -------------------------------------------------------------
    # Test 2 : Scan automatique de fichiers SQL
    # -------------------------------------------------------------
    print("\n[TEST 2] Scan automatique des fichiers SQL de migration...")
    scanner = CISQLScanner(dialect="postgresql", audit_logger=logger)
    file_path = os.path.join(TEST_MIGRATION_DIR, "V1__slow_query.sql")
    reports = scanner.scan_file(file_path)
    print(f" -> Requêtes trouvées dans le fichier : {len(reports)}")
    assert len(reports) == 1
    rep = reports[0]
    assert rep["status"] == "SUCCESS"
    assert rep["index_recommendation"]["has_recommendation"] is True
    print(f" -> DDL généré : {rep['index_recommendation']['ddl']}")
    print(" -> Validation Test 2 : OK.")

    # -------------------------------------------------------------
    # Test 3 : Détection de commandes critiques et blocage
    # -------------------------------------------------------------
    print("\n[TEST 3] Détection de commandes destructives dans le scan...")
    danger_file = os.path.join(TEST_MIGRATION_DIR, "V2__dangerous_drop.sql")
    danger_reports = scanner.scan_file(danger_file)
    assert len(danger_reports) == 1
    assert danger_reports[0]["status"] == "BLOCKED"
    print(f" -> Blocage confirmé : {danger_reports[0]['reasons']}")
    print(" -> Validation Test 3 : OK.")

    # -------------------------------------------------------------
    # Test 4 : Génération du rapport Markdown pour Pull Request
    # -------------------------------------------------------------
    print("\n[TEST 4] Génération du rapport de Pull Request (Markdown)...")
    has_critical, all_reports, md_report = scanner.scan_directory(TEST_MIGRATION_DIR)
    print(f" -> Présence de problèmes critiques : {has_critical}")
    print(" -> Aperçu du Markdown généré :\n" + md_report)
    assert has_critical is True
    assert "### 🤖 DBA Copilot" in md_report
    assert "ÉCHEC CI" in md_report
    assert "V1__slow_query.sql" in md_report
    assert "V2__dangerous_drop.sql" in md_report
    print(" -> Validation Test 4 : OK.")

    # -------------------------------------------------------------
    # Test 5 : Exécution du module CLI en Subprocess
    # -------------------------------------------------------------
    print("\n[TEST 5] Exécution du scanner CI via commande terminal...")
    md_output_file = "test_pr_report_ci.md"
    cmd = [
        sys.executable, "-m", "src.ci.sql_scanner",
        "--dir", TEST_MIGRATION_DIR,
        "--output-md", md_output_file
    ]
    res_sub = subprocess.run(cmd, capture_output=True, text=True)
    # Le scanner doit échouer (exit code 1) car il y a une commande destructive
    print(f" -> Code de retour CLI : {res_sub.returncode} (Attendu : 1)")
    assert res_sub.returncode == 1
    assert os.path.exists(md_output_file)
    print(" -> Fichier de rapport créé avec succès.")

    # Nettoyage des fichiers temporaires
    if os.path.exists(TEST_AUDIT_DB):
        os.remove(TEST_AUDIT_DB)
    if os.path.exists(TEST_MIGRATION_DIR):
        shutil.rmtree(TEST_MIGRATION_DIR)
    if os.path.exists(md_output_file):
        os.remove(md_output_file)
    if os.path.exists("dba_audit_trail.db"):
        os.remove("dba_audit_trail.db")

    print("\n" + "=" * 70)
    print(" TOUS LES TESTS DE LA PARTIE 8 SONT VALIDÉS AVEC SUCCÈS (5/5)")
    print("=" * 70 + "\n")

if __name__ == "__main__":
    run_tests()

