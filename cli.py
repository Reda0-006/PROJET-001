# -*- coding: utf-8 -*-
"""
Interface en Ligne de Commande (CLI) pour l'Agent DBA (Partie 7).
Permet aux développeurs et DBA d'exécuter des diagnostics, de générer du SQL
ou de démarrer l'API REST directement depuis le terminal.
"""

import sys
import argparse
import json
from src.agent import DBAgent
from src.simulator.hypopg_simulator import HypoPGSimulator

def cmd_analyze(args):
    """Analyse une requête SQL passée en ligne de commande ou via un fichier."""
    sql = args.sql
    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            sql = f.read()

    if not sql:
        print("\033[91mErreur: Vous devez fournir une requête SQL via --sql ou --file.\033[0m")
        sys.exit(1)

    explain_data = None
    if args.explain_file:
        with open(args.explain_file, "r", encoding="utf-8") as f:
            explain_data = json.load(f)

    agent = DBAgent(dialect=args.dialect)
    report = agent.analyze_query(sql, explain_data)

    print("\n" + "=" * 65)
    print(" RAPPORT D'ANALYSE SQL - AGENT DBA COPILOT")
    print("=" * 65)
    print(f"Statut       : {report['status']}")
    if report.get("fingerprint"):
        print(f"Fingerprint  : {report['fingerprint']}")
        print(f"Paramètres   : {report['extracted_parameters_count']} constantes masquées (PII).")
        print(f"\n[Requête Sanitisée] :\n{report['sanitized_sql'].strip()}")

    if report.get("explain_diagnosis"):
        diag = report["explain_diagnosis"]
        print(f"\n[Diagnostic EXPLAIN] - Score de Santé : {diag['health_score']}/100")
        for item in diag["diagnostics"]:
            print(f" - [{item['severity']}] {item['message']}")
            print(f"   Action recommandée : {item['action']}")

    if report.get("human_explanation"):
        print(f"\n[Explication Mentor DBA] :\n{report['human_explanation']}")

    if report.get("index_recommendation") and report["index_recommendation"].get("has_recommendation"):
        idx = report["index_recommendation"]
        print(f"\n[Recommandation d'Index Non-Bloquant] :")
        print(f" - Table     : {idx['table']}")
        print(f" - Clés      : {idx['ordered_columns']}")
        print(f" - DDL       : \033[92m{idx['ddl']}\033[0m")
        if "simulation" in idx:
            print(f" - Gain prédit : +{idx['simulation']['gain_percent']}% (Confiance: {idx['simulation']['confidence']})")
        if "estimated_size" in idx:
            print(f" - Empreinte   : ~{idx['estimated_size']['estimated_mb']} Mo ({idx['estimated_size']['impact_assessment']})")

    if report["status"] == "BLOCKED":
        print(f"\n\033[91m[ALERTE SÉCURITÉ]\033[0m : {report['message']}")
        print(f"Raisons : {report['reasons']}")
    print("=" * 65 + "\n")

def cmd_ask(args):
    """Traduit une question métier en requête SQL avec ancrage au schéma."""
    agent = DBAgent(dialect=args.dialect)
    res = agent.ask(args.question)

    print("\n" + "=" * 65)
    print(" GÉNÉRATION TEXT-TO-SQL SÉCURISÉE")
    print("=" * 65)
    print(f"Question : \"{args.question}\"")
    print(f"Statut   : {res['status']}")

    if res["status"] == "SUCCESS":
        print(f"\n[SQL Recommandé] :\n\033[94m{res['generated_sql']}\033[0m")
        print(f"\nTables utilisées : {res['tables_involved']}")
        print(f"Garde-fous       : Read-Only={res['safety_checks']['is_read_only']}, LIMIT présent={res['safety_checks']['has_limit_guard']}")
    else:
        print(f"\033[91mMessage : {res.get('message')}\033[0m")
    print("=" * 65 + "\n")

def cmd_simulate(args):
    """Simule l'impact d'un index sans créer d'objet physique en base."""
    sim = HypoPGSimulator.simulate_cost_differential(
        current_cost=args.cost,
        table_rows=args.rows,
        has_equality=not args.no_equality
    )
    size = HypoPGSimulator.estimate_index_size(table_rows=args.rows)

    print("\n" + "=" * 65)
    print(" SIMULATION WHAT-IF & ESTIMATION DISQUE")
    print("=" * 65)
    print(f"Coût initial      : {args.cost:,.1f}")
    print(f"Volume estimé     : {args.rows:,} lignes")
    print(f"Coût prédit B-Tree: {sim['simulated_cost']:,.1f}")
    print(f"Gain estimé       : \033[92m+{sim['gain_percent']}%\033[0m (Accélération x{sim['speedup_factor']})")
    print(f"Niveau confiance  : {sim['confidence']}")
    print(f"Taille estimée    : {size['estimated_mb']} Mo ({size['impact_assessment']})")
    print("=" * 65 + "\n")

def cmd_slowlog(args):
    """Analyse un fichier de journal de requêtes lentes (PostgreSQL / MySQL)."""
    import os
    if not os.path.exists(args.file):
        print(f"\033[91mErreur : Fichier '{args.file}' introuvable.\033[0m")
        sys.exit(1)

    with open(args.file, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    agent = DBAgent(dialect=args.dialect)
    report = agent.analyze_slow_query_log(content, max_queries=args.limit)

    print("\n" + "=" * 70)
    print(" 🐢 ANALYSE DU JOURNAL DES REQUÊTES LENTES (SLOW QUERY LOG)")
    print("=" * 70)
    print(f"Fichier analysé          : {args.file}")
    print(f"Requêtes lentes trouvées : {report['total_queries_found']}")
    print(f"Top requêtes auditées    : {report['analyzed_count']}")
    print("=" * 70)

    for i, q in enumerate(report["slowest_queries"], 1):
        dur = q.get("logged_duration_ms", 0.0)
        print(f"\n▶ [{i}] Durée journalisée : \033[91m{dur:,.1f} ms\033[0m ({q.get('source_engine')})")
        print(f"    Requête     : {q['sanitized_sql'].strip()[:90]}...")
        if q.get("explain_diagnosis"):
            print(f"    Score Santé : {q['explain_diagnosis']['health_score']}/100")
        if q.get("index_recommendation") and q["index_recommendation"].get("has_recommendation"):
            print(f"    Index       : \033[92m{q['index_recommendation']['ddl']}\033[0m")
            if "simulation" in q["index_recommendation"]:
                print(f"    Gain Prédit : \033[92m+{q['index_recommendation']['simulation']['gain_percent']}%\033[0m")
    print("\n" + "=" * 70 + "\n")

def cmd_serve(args):
    """Démarre le serveur API FastAPI."""
    import uvicorn
    print(f"\n Démarrage de l'API DBA Copilot sur http://{args.host}:{args.port}")
    print(f" Documentation Swagger interactive sur http://{args.host}:{args.port}/docs\n")
    uvicorn.run("src.api.server:app", host=args.host, port=args.port, reload=args.reload)

def cmd_interactive(args):
    """Lance une console interactive (REPL) pour auditer des requêtes en direct."""
    print("\n" + "=" * 65)
    print(" 🚀 AGENT DBA COPILOT - CONSOLE INTERACTIVE (REPL)")
    print("=" * 65)
    print(" Commandes disponibles :")
    print("   • analyze <sql>     : Auditer une requête et recommander l'index")
    print("   • ask <question>    : Traduire du langage naturel en SQL")
    print("   • sim <cost> <rows> : Simuler l'impact d'un index virtuel")
    print("   • exit / quit       : Quitter la session")
    print("=" * 65 + "\n")

    agent = DBAgent(dialect=getattr(args, "dialect", "postgresql"))

    while True:
        try:
            line = input("\033[92mdba-copilot >\033[0m ").strip()
            if not line:
                continue
            if line.lower() in ["exit", "quit", "q"]:
                print("Fermeture de la session. Au revoir !")
                break

            parts = line.split(maxsplit=1)
            cmd = parts[0].lower()
            arg = parts[1] if len(parts) > 1 else ""

            if cmd == "analyze":
                if not arg:
                    print("\033[93mUsage: analyze SELECT ... FROM ... WHERE ...\033[0m")
                    continue
                fake_explain = {"Node Type": "Seq Scan", "Total Cost": 15000.0, "Plan Rows": 150000}
                rep = agent.analyze_query(arg, fake_explain)
                print(f"\n[Statut] : {rep['status']}")
                if rep['status'] == 'BLOCKED':
                    print(f"\033[91m[BLOQUÉ]\033[0m : {rep['message']} ({rep['reasons']})")
                else:
                    print(f"[Fingerprint] : {rep['fingerprint']}")
                    if rep.get('index_recommendation') and rep['index_recommendation'].get('has_recommendation'):
                        idx = rep['index_recommendation']
                        print(f"[Index Préconisé] : \033[92m{idx['ddl']}\033[0m")
                        if 'simulation' in idx:
                            print(f"[Gain Prédit]     : \033[92m+{idx['simulation']['gain_percent']}%\033[0m (Accélération x{idx['simulation']['speedup_factor']})")
                print()

            elif cmd == "ask":
                if not arg:
                    print("\033[93mUsage: ask <votre question métier>\033[0m")
                    continue
                res = agent.ask(arg)
                print(f"\n[SQL Recommandé] :\n\033[94m{res.get('generated_sql') or res.get('message')}\033[0m\n")

            elif cmd == "sim":
                p = arg.split()
                if len(p) < 2:
                    print("\033[93mUsage: sim <cout_initial> <nombre_lignes>\033[0m")
                    continue
                c, r = float(p[0]), int(p[1])
                diff = HypoPGSimulator.simulate_cost_differential(c, r)
                sz = HypoPGSimulator.estimate_index_size(r)
                print(f"\n[Gain Prédit] : \033[92m+{diff['gain_percent']}%\033[0m | Accélération : x{diff['speedup_factor']} | Taille : ~{sz['estimated_mb']} Mo\n")

            else:
                print(f"\033[91mCommande inconnue : '{cmd}'. Utilisez 'analyze', 'ask', 'sim' ou 'exit'.\033[0m")

        except (KeyboardInterrupt, EOFError):
            print("\nSession interrompue.")
            break

def main():
    parser = argparse.ArgumentParser(description="CLI Développeur - Agent Intelligent DBA Copilot")
    subparsers = parser.add_subparsers(dest="command", help="Commandes disponibles")

    # Commande 'analyze'
    p_analyze = subparsers.add_parser("analyze", help="Audite et optimise une requête SQL")
    p_analyze.add_argument("--sql", type=str, help="Requête SQL brute à analyser")
    p_analyze.add_argument("-f", "--file", type=str, help="Fichier contenant la requête SQL")
    p_analyze.add_argument("--explain-file", type=str, help="Fichier JSON du plan EXPLAIN")
    p_analyze.add_argument("--dialect", type=str, default="postgresql", help="Dialecte SGBD (postgresql, mysql, sqlite)")
    p_analyze.set_defaults(func=cmd_analyze)

    # Commande 'ask'
    p_ask = subparsers.add_parser("ask", help="Convertit une question métier en requête SQL")
    p_ask.add_argument("question", type=str, help="Question en langage naturel")
    p_ask.add_argument("--dialect", type=str, default="postgresql", help="Dialecte cible")
    p_ask.set_defaults(func=cmd_ask)

    # Commande 'simulate'
    p_sim = subparsers.add_parser("simulate", help="Simule le gain d'un index hypothétique")
    p_sim.add_argument("--cost", type=float, required=True, help="Coût initial du plan")
    p_sim.add_argument("--rows", type=int, required=True, help="Nombre de lignes de la table")
    p_sim.add_argument("--no-equality", action="store_true", help="Filtre sans clause d'égalité stricte")
    p_sim.set_defaults(func=cmd_simulate)

    # Commande 'serve'
    p_serve = subparsers.add_parser("serve", help="Démarre le serveur API REST FastAPI")
    p_serve.add_argument("--host", type=str, default="127.0.0.1", help="Adresse d'écoute")
    p_serve.add_argument("--port", type=int, default=8000, help="Port d'écoute")
    p_serve.add_argument("--reload", action="store_true", help="Mode rechargement automatique")
    p_serve.set_defaults(func=cmd_serve)

    # Commande 'interactive' (REPL)
    p_interactive = subparsers.add_parser("interactive", help="Démarre la console interactive REPL")
    p_interactive.add_argument("--dialect", type=str, default="postgresql", help="Dialecte SGBD cible")
    p_interactive.set_defaults(func=cmd_interactive)

    # Commande 'slowlog'
    p_slowlog = subparsers.add_parser("slowlog", help="Analyse un fichier de journal des requêtes lentes")
    p_slowlog.add_argument("-f", "--file", type=str, required=True, help="Chemin vers le fichier de log")
    p_slowlog.add_argument("--limit", type=int, default=5, help="Nombre maximal de requêtes les plus lentes à auditer")
    p_slowlog.add_argument("--dialect", type=str, default="postgresql", help="Dialecte SGBD (postgresql, mysql)")
    p_slowlog.set_defaults(func=cmd_slowlog)

    args = parser.parse_args()
    if hasattr(args, "func"):
        args.func(args)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()

