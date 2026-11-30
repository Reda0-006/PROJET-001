# Agent de Gestion & d'Optimisation de Base de Données (DBA Copilot)

Assistant intelligent pour développeurs et DBA spécialisé dans la détection des requêtes lentes, l'analyse des plans `EXPLAIN`, la recommandation d'index composites non-bloquants, la simulation virtuelle (HypoPG) et la génération Text-to-SQL sécurisée.

---

## 1. Arborescence du Projet

```text
deploiment/
├── Cahier_des_Charges_Agent_DBA.pdf   # Cahier des charges et architecture complète (PDF)
├── requirements.txt                   # Spécification des dépendances Python (FastAPI, Pydantic, Uvicorn, HTTPX)
├── start.sh                           # Script de démarrage rapide (Dashboard Web & API)
├── stop.sh                            # Script d'arrêt propre
├── main.py                            # Banc d'essai et démonstrateur interactif (Cas 1, 2, 3)
├── demo_live_db.py                    # Démo réelle sur base SQLite (50 000 lignes, index, +80% de gain)
├── run_all_tests.py                   # Valideur global des 8 parties (100% de succès)
├── benchmark.py                       # Banc de mesure comparatif réel (100 000 lignes, gains jusqu'à +99%)
├── cli.py                             # Interface en ligne de commande (CLI avec mode REPL interactif)
├── README.md                          # Guide de démarrage et documentation
├── docker-compose.yml                 # Orchestration Docker (DBA Agent + PostgreSQL)
├── Dockerfile                         # Image conteneurisée sécurisée
└── src/
    ├── __init__.py
    ├── agent.py                       # Orchestrateur central DBAgent
    ├── core/                          # Sanitisation PII, analyseurs et Text-to-SQL
    ├── connectors/                    # Connecteurs SGBD (PostgreSQL, MySQL, SQLite)
    ├── catalog/                       # Introspection de schéma & cache TTL
    ├── simulator/                     # Simulateur What-If HypoPG
    ├── api/                           # Serveur REST FastAPI, modèles Pydantic & Dashboard Web
    ├── audit/                         # Journalisation persistante SQLite & métriques
    └── ci/                            # Scanner CI/CD pour PRs et migrations SQL
```

---

## 2. Découpage Opérationnel (WBS / Parties 1 à 8)

| Partie | Intitulé & Périmètre | Composants Clés | Statut |
| :--- | :--- | :--- | :---: |
| **P1** | Passerelle de Sécurité & Masquage PII | `src/core/sanitizer.py` | ✅ **Validé 100%** |
| **P2** | Analyseur d'Anti-Patterns EXPLAIN | `src/core/analyzer.py` | ✅ **Validé 100%** |
| **P3** | Recommandation d'Index Composite & DDL Non-Bloquant | `src/core/advisor.py` | ✅ **Validé 100%** |
| **P4** | Connecteurs SGBD & Cache de Schéma | `src/connectors/`, `src/catalog/` | ✅ **Validé 100%** |
| **P5** | Moteur Text-to-SQL & Intégration LLM | `src/core/text2sql.py`, `src/core/llm_client.py` | ✅ **Validé 100%** |
| **P6** | Simulation d'Index Virtuels (What-If) | `src/simulator/hypopg_simulator.py` | ✅ **Validé 100%** |
| **P7** | API REST FastAPI, Interface CLI & Dashboard Web | `src/api/`, `cli.py` | ✅ **Validé 100%** |
| **P8** | Intégration CI/CD & Audit Trail | `src/ci/`, `src/audit/` | ✅ **Validé 100%** |

---

## 3. Lancement Rapide

### Option A : Démarrer le Serveur & l'Interface Web (Recommandé)

```bash
cd deploiment
./start.sh
```

Une fois démarré, accédez directement à :
- **🖥️ Dashboard Web Interactif** : [http://localhost:8000](http://localhost:8000)
- **📖 Documentation Swagger OpenAPI** : [http://localhost:8000/docs](http://localhost:8000/docs)
- **🩺 Endpoint Healthcheck** : [http://localhost:8000/health](http://localhost:8000/health)

Pour arrêter le serveur :
```bash
./stop.sh
```

---

### Option B : Exécuter la Validation Complète des Tests (100%)

Valide l'ensemble des 8 parties du projet :

```bash
.venv/bin/python run_all_tests.py
```

---

### Option C : Démonstration sur Base Réelle (SQLite 50 000 lignes)

Initialise 50 000 lignes réelles, mesure la lenteur d'un scan séquentiel, applique l'index recommandé et constate un gain d'environ **+80%** :

```bash
.venv/bin/python demo_live_db.py
```

---

### Option D : Utiliser l'Interface CLI

```bash
# Traduire une question métier en SQL
.venv/bin/python cli.py ask "Quels sont les meilleurs clients par chiffre d'affaires ?"

# Simuler le gain d'un index hypothétique
.venv/bin/python cli.py simulate --cost 18000 --rows 250000

# Auditer une requête SQL
.venv/bin/python cli.py analyze --sql "SELECT id, email FROM users WHERE pays = 'France' ORDER BY date_inscr DESC LIMIT 10;"

# Lancer la console interactive REPL
.venv/bin/python cli.py interactive
```

---

### Option E : Exécuter le Benchmark Comparatif Empirique (100 000 lignes)

Mesure les performances sur 3 scénarios réels avec et sans index recommandé :

```bash
.venv/bin/python benchmark.py
```

