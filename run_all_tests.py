# -*- coding: utf-8 -*-
"""
Exécuteur Global de Tests (Banc d'Intégration Complet).
Valide successivement toutes les parties du projet DBA Copilot (Parties 1 à 8).
"""

import subprocess
import sys

TEST_SUITES = [
    ("PARTIE 1-3 : Socle Moteur & Banc Démonstrateur", "main.py"),
    ("PARTIE 4   : Connecteurs SGBD & Cache de Schéma", "test_partie4.py"),
    ("PARTIE 5   : Moteur Text-to-SQL & Intégration LLM", "test_partie5.py"),
    ("PARTIE 6   : Simulation d'Index Virtuels (What-If)", "test_partie6.py"),
    ("PARTIE 7   : API REST FastAPI & Interface CLI", "test_partie7.py"),
    ("PARTIE 8   : Intégration CI/CD & Audit Trail", "test_partie8.py"),
    ("IA GEN/NLP : RAG de Schéma, AST sqlglot & Auto-Correction", "test_genai_nlp.py"),
    ("EVAL/MLOPS : Execution Accuracy & Observabilité LLM", "test_eval_mlops.py"),
    ("DATA/SGBD  : Hygiène d'Indexation & HypoPG Hybride", "test_data_sgbd.py"),
]

def run_all():
    print("\n" + "=" * 75)
    print(" 🚀 VALIDATION GLOBALE DU PROJET : AGENT DBA COPILOT (8 PARTIES)")
    print("=" * 75)

    passed_count = 0
    total_count = len(TEST_SUITES)

    for title, script in TEST_SUITES:
        print(f"\n▶ Exécution : {title} ({script})...")
        res = subprocess.run([sys.executable, script], capture_output=True, text=True)
        if res.returncode == 0:
            print(f"  \033[92m✔ SUCCÈS\033[0m")
            passed_count += 1
        else:
            print(f"  \033[91m✘ ÉCHEC\033[0m")
            print(res.stderr or res.stdout)

    print("\n" + "=" * 75)
    if passed_count == total_count:
        print(f" \033[92m🎉 EXCELLENT : 100% DES SUITES DE TESTS SONT VALIDÉES ({passed_count}/{total_count}) !\033[0m")
        print(" Le système DBA Copilot est entièrement opérationnel et prêt pour le déploiement.")
    else:
        print(f" \033[91mATTENTION : {passed_count}/{total_count} suites validées.\033[0m")
    print("=" * 75 + "\n")

if __name__ == "__main__":
    run_all()

