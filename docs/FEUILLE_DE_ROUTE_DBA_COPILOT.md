# Projet intégrateur d’IA générative multimodale et agentique

## Feuille de route du projet — DBA Copilot
**Superviseur :** Pr. Mohamed YOUSSFI  
**Équipe :** Anass Lahmar & Reda Saadoune  
**Dépôt du projet :** `deploiment` (`/home/reda/Bureau/deploiment-rrr/deploiment`)

---

## Objectif général
Construire progressivement un **assistant intelligent (DBA Copilot)** destiné aux développeurs backend et administrateurs de bases de données (DBA), capable d’exploiter le dictionnaire de schéma, d'analyser des requêtes SQL lentes et des plans d’exécution `EXPLAIN` (textuels et visuels), de produire des diagnostics sourcés et des recommandations d'index composites non-bloquants, de simuler des index virtuels via MCP (`HypoPG`) et de préparer des interventions DDL soumises à validation humaine obligatoire (*Human-in-the-Loop*). Le système applique des transactions en lecture seule stricte et ne remplace pas un DBA habilité.

---

## Synthèse du planning

| Étape | Période | Version livrée |
| :--- | :--- | :--- |
| **1. Socle SQL, analyse EXPLAIN et RAG de schéma** | Semaine 1 | **V1 — Assistant textuel & Diagnostic SQL** |
| **2. Multimodalité et fine-tuning / reranking** | Semaines 2–3 | **V2 — Assistant multimodal & Visualiseur** |
| **3. Orchestration agentique et MCP SGBD** | Semaine 4 | **V3 — Assistant agentique & Simulateur What-If** |
| **4. Bot, sécurité, CI/CD et déploiement** | Semaines 5–6 | **V4 — Solution intégrée & Audit Trail** |

---

## Étape 1 — Socle SQL, analyse EXPLAIN et RAG de schéma
**Période :** Semaine 1  
**Objectif :** Développer un premier assistant d'analyse SQL, de détection d'anti-patterns et de questions-réponses techniques appuyé sur le dictionnaire de données SGBD et la documentation des plans d'exécution.

### Travaux à réaliser
* Préparer un corpus d’anti-patterns SQL (`Seq Scan`, `Sort Spill`, `Nested Loops`, `SELECT *`) et schémas relationnels de référence (e-commerce, TPC-H).
* Mettre en place la passerelle de sécurité et de sanitisation PII (anonymisation regex/AST des littéraux en `:val_str_1`, calcul d'empreinte SHA-256 fingerprint).
* Découper et indexer les métadonnées de schéma (`information_schema`, types de colonnes, contraintes, index existants, statistiques de tables).
* Générer les embeddings (BGE-M3) et indexer le corpus technique (règles B-Tree, documentation PostgreSQL/MySQL) dans Qdrant.
* Créer la chaîne RAG et Text-to-SQL avec LangChain, Schema Guard anti-hallucination, une API FastAPI et une interface Web/CLI minimale.

### Livrables
| Référence | Livrable attendu |
| :---: | :--- |
| **L1.1** | Note de cadrage et architecture globale (DBA Copilot) |
| **L1.2** | Passerelle de sanitisation PII et module de sécurité AST |
| **L1.3** | Cache de catalogue SGBD et index vectoriel des connaissances SQL |
| **L1.4** | API FastAPI et moteur Text-to-SQL / analyseur EXPLAIN |
| **L1.5** | Interface de démonstration Web et banc d’essai CLI |
| **L1.6** | Rapport de tests de sécurité (injection SQL, masquage PII) |

**Critère de validation :** Une requête SQL lente soumise produit un score de santé (/100), l'identification claire de l'anti-pattern (ex. `Seq Scan`) et une explication sourcée fondée sur le schéma réel sans fuite de PII.

---

## Étape 2 — IA multimodale et fine-tuning
**Période :** Semaines 2–3  
**Objectif :** Étendre l'assistant aux représentations graphiques (arbres visuels de plans d'exécution `EXPLAIN` pgAdmin/DBeaver, diagrammes entité-relation ERD, courbes de monitoring) et adapter un reranker de colonnes d'indexation.

### Travaux à réaliser
* Intégrer un VLM à poids ouverts, par exemple `Qwen2.5-VL-7B-Instruct`.
* Extraire et structurer les nœuds de l'arbre d'exécution (coûts, filtres, lectures I/O) depuis des captures de plans graphiques et diagrammes ERD.
* Fusionner l'analyse visuelle et le texte SQL avec un encodeur multimodal et aligner les métadonnées de colonnes.
* Préparer 800 à 1 500 paires d’exemples vérifiés (requêtes, plans EXPLAIN et index composites optimaux) pour adapter un reranker d'index.
* Comparer les configurations sans reranker, avec reranker initial et reranker adapté (nDCG@5, MRR@10 sur la sélection des colonnes B-Tree : Égalités $\rightarrow$ Plages $\rightarrow$ Tris).
* Produire des sorties structurées Pydantic (Score /100, goulot identifié, colonnes cibles, DDL non-bloquant et snippets ORM Django/SQLAlchemy/Prisma).

### Livrables
| Référence | Livrable attendu |
| :---: | :--- |
| **L2.1** | Module VLM d’analyse des captures de plans graphiques et schémas ERD |
| **L2.2** | Pipeline RAG multimodal texte SQL + capture graphique |
| **L2.3** | Jeu de données d’adaptation et benchmarking d’indexation composite |
| **L2.4** | Reranker d’index composites adapté et versionné |
| **L2.5** | Rapport comparatif des métriques (nDCG@5, MRR@10) |
| **L2.6** | Application V2 texte SQL + capture de plan / diagramme ERD |

**Critère de validation :** La capture d'un plan d'exécution graphique produit un diagnostic exact du nœud le plus coûteux et la suggestion des colonnes à indexer avec justification technique.

---

## Étape 3 — Orchestration agentique et MCP
**Période :** Semaine 4  
**Objectif :** Intégrer l'orchestration agentique (LangGraph) et l'exposition d'outils SGBD via le protocole MCP (*Model Context Protocol*) sous contrôle strict (*Human-in-the-Loop*).

### Travaux à réaliser
* Concevoir le graphe d'états et de transitions avec LangGraph (Sanitisation $\rightarrow$ Introspection Schéma $\rightarrow$ Diagnostic EXPLAIN $\rightarrow$ Advisor Composite $\rightarrow$ Simulation What-If $\rightarrow$ Approbation).
* Développer un serveur MCP spécialisé DBA simulant et interfaçant le SGBD en toute sécurité.
* Exposer `get_table_schema(table_name)`, `explain_query(query_sql)`, `simulate_virtual_index(table, columns)` et `create_index_concurrently(table, columns, approval_token)`.
* Intégrer un client MCP et les contrôles d'autorisation côté serveur avec session transactionnelle en lecture seule (`SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY`).
* Simuler les index virtuels via HypoPG sans écriture disque (estimation mathématique du différentiel de coût et de l'empreinte en Mo).
* Mettre en place l'interruption de workflow pour validation humaine explicite (*Human-in-the-Loop*) avant toute opération DDL ; associer l'approbation au token unique et garantir l'idempotence (`IF NOT EXISTS`).

### Livrables
| Référence | Livrable attendu |
| :---: | :--- |
| **L3.1** | Workflow LangGraph / Agent orchestrateur documenté |
| **L3.2** | Serveur MCP DBA de démonstration (outils de schéma, explain et simulation) |
| **L3.3** | Client MCP intégré avec isolation read-only |
| **L3.4** | Simulateur What-If HypoPG (gain % et empreinte Mo) |
| **L3.5** | Validation humaine explicite et contrôle des tokens d’approbation |
| **L3.6** | Démonstration de bout en bout du cycle d'optimisation |

**Critère de validation :** L'assistant consulte le schéma SGBD via MCP, simule virtuellement le gain d'indexation (+80% à +99%) et ne génère le DDL applicable qu'après validation explicite de l'opérateur.

---

## Étape 4 — Client Web, Telegram/Discord, sécurité et déploiement
**Période :** Semaines 5–6  
**Objectif :** Rendre le système accessible par Web Dashboard et messagerie (Telegram / Discord), intégrer un scanner CI/CD, assurer la sécurité en profondeur et déployer une solution reproductible conteneurisée.

### Travaux à réaliser
* Développer au choix un bot Telegram (`aiogram` ou `python-telegram-bot`) ou Discord (`discord.py`), relié à FastAPI et au Dashboard Web.
* Prendre en charge questions Text-to-SQL, envoi de captures de plans, audit de requêtes lentes, simulation HypoPG, approbation et annulation de DDL.
* Associer les comptes et sessions à des identités applicatives autorisées (RBAC : Développeur vs DBA validateur) ; vérifier les permissions côté serveur.
* Déployer les services avec Docker Compose (DBA Agent, PostgreSQL avec HypoPG, Qdrant/Redis, Dashboard Web) et versionner dépendances et prompts.
* Mettre en place les tests d'intégration (100% de succès sur les 8 parties du WBS), tests d'injection SQL / AST guard et contrôle d'accès.
* Évaluer sur un benchmark réel de 100 000 lignes et suivre latence (<50 ms), gains réels (+81% à +99%), sécurité et ressources ; documenter les limites.

### Livrables
| Référence | Livrable attendu |
| :---: | :--- |
| **L4.1** | Bot Telegram ou Discord opérationnel et Dashboard Web interactif |
| **L4.2** | Backend FastAPI intégré avec gestion des identités et RBAC |
| **L4.3** | Docker Compose, Dockerfile et scripts d'exploitation (`start.sh`, `stop.sh`) |
| **L4.4** | Tests automatisés, scanner CI/CD GitHub Actions et sécurité |
| **L4.5** | Rapport de benchmark comparatif (100 000 lignes, latence, I/O) |
| **L4.6** | Journal d'audit persistant (Audit Trail) et documentation technique |
| **L4.7** | Démonstration et soutenance finale |

**Critère de validation :** Depuis le Web ou Telegram/Discord, un utilisateur soumet une requête ou capture de plan, obtient un diagnostic instantané, visualise la simulation HypoPG et approuve un index non-bloquant en production ; les requêtes destructives sont strictement bloquées.

---

## Commandes proposées pour le bot & CLI

| Commande indicative | Fonction |
| :--- | :--- |
| `/start` | Initialiser une session et choisir le SGBD cible |
| `/ask` | Question métier en langage naturel (Text-to-SQL sécurisé) |
| `/explain` | Diagnostiquer une requête SQL lente ou analyser un journal |
| `/analyze` | Analyser une capture de plan graphique ou diagramme ERD |
| `/recommend` | Recommander un index composite B-Tree optimisé |
| `/simulate` | Simuler le gain virtuel et l'empreinte disque (HypoPG) |
| `/approve` | Approuver l'exécution du DDL non-bloquant en production |
| `/audit` | Consulter l'historique et les métriques de gouvernance |

---

## Évaluation pédagogique proposée

| Étape | Intitulé | Pondération |
| :---: | :--- | :---: |
| **1** | RAG de schéma & Analyse SQL | **20 %** |
| **2** | Multimodalité et fine-tuning | **30 %** |
| **3** | Agentique et MCP | **30 %** |
| **4** | Client, CI/CD et déploiement | **20 %** |

> *À chaque jalon : code source versionné, README, procédure d’exécution, tests et démonstration.*  
> *Les quatre étapes constituent des incréments successifs d’une seule application, et non quatre projets indépendants.*

---

## Contraintes transversales

1. **Confidentialité & Masquage PII (RGPD) :** Anonymisation systématique de tous les littéraux de valeurs (chaînes, nombres, adresses, emails masqués en `:val_str_1`, `:val_num_1`) et calcul d'une empreinte cryptographique SHA-256 (fingerprint unique). Aucune donnée métier sensible n'est transmise aux modèles de langage.
2. **Isolation des transactions & Mode Lecture Seule :** Les sessions d'analyse et d'introspection sont obligatoirement verrouillées en lecture seule stricte (`SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY`), interdisant physiquement toute altération imprévue de la base.
3. **Approbation humaine obligatoire (Human-in-the-Loop) :** Aucun ordre DDL de modification de structure (création d'index, refactorisation) ne peut être exécuté automatiquement sans confirmation explicite d'un administrateur habilité avec jeton unique (token d'approbation lié au contenu exact de l'opération).
4. **Non-blocage applicatif en production (Zéro Downtime) :** Interdiction formelle de créer des index avec verrou exclusif (`ShareLock`). Génération exclusive de syntaxe non-bloquante (`CREATE INDEX CONCURRENTLY IF NOT EXISTS` sous PostgreSQL) garantissant la continuité des transactions d'écriture.
5. **Multi-framework & Alignement ORM :** Pour chaque recommandation d'index composite B-Tree (selon la règle Égalités $\rightarrow$ Plages $\rightarrow$ Tris), l'assistant produit à la fois le DDL SQL natif et les définitions de modèles pour les principaux ORM applicatifs (Django, SQLAlchemy, Prisma).
6. **Gouvernance & Audit Trail infalsifiable :** Journalisation persistante (SQLite / PostgreSQL) de chaque requête analysée, empreinte SHA-256, score de santé, recommandation générée, identité de l'opérateur et statut de validation pour une traçabilité totale.
7. **Rigueur métrique & Vérification expérimentale :** Les prédictions théoriques et simulations virtuelles (HypoPG) sont présentées comme des estimations mathématiques d'I/O et systématiquement confrontées à des benchmarks réels reproductibles (ex. banc de test sur 100 000 lignes mesurant +81% à +99% de gain réel).

