# Livrable 1 : Descriptif du Projet Mis à Jour

**Rédacteur** : Anass Lahmar   **Relecteur** : Reda Saadoune

## 1.1 Contexte et problème
En production, plus de 70% des dégradations de performance proviennent de requêtes SQL inefficaces provoquant des balayages complets de tables (*Full Table Scan / Seq Scan*), des tris temporaires sur disque (*Sort Spill*) ou des jointures mal indexées. Aujourd'hui, les développeurs manquent d'outils simples pour interpréter les plans d'exécution `EXPLAIN`, et les DBA interviennent en pompier lors des incidents critiques. De plus, créer des index à chaud sans précaution pose des verrous exclusifs (`ShareLock`) qui bloquent les transactions applicatives.

## 1.2 Objectif
Concevoir et déployer un **Agent Intelligent d'Optimisation de Base de Données (DBA Copilot)** capable d'analyser les requêtes lentes et les plans `EXPLAIN`, d'identifier la cause racine des goulots, de recommander des index composites non-bloquants avec simulation mathématique de gain, et de traduire des questions métier en requêtes SQL sécurisées.

## 1.3 Utilisateurs cibles et scénario d'usage principal
- **Utilisateurs cibles** : Développeurs Backend, Lead Développeurs, Administrateurs de bases de données (DBA) et Ingénieurs DevOps.
- **Scénario d'usage principal** :
  1. Le développeur (ou le pipeline CI/CD) soumet une requête SQL lente ou un journal de requêtes lentes (*Slow Query Log*).
  2. L'Agent applique un masquage des données sensibles (PII / RGPD) et calcule l'empreinte unique de la requête (*Fingerprint*).
  3. L'Agent examine le plan d'exécution `EXPLAIN`, évalue le score de santé (/100) et explique le problème en clair.
  4. L'Agent conçoit l'index composite optimal selon la règle de sélectivité B-Tree (Égalités $\rightarrow$ Plages $\rightarrow$ Tris) et fournit le DDL non-bloquant de production (`CONCURRENTLY`) ainsi que les définitions ORM (Django, SQLAlchemy, Prisma).
  5. L'Agent simule mathématiquement le différentiel de coût (gain estimé de +80% à +99%) et calcule l'empreinte disque en Mo avant toute modification physique.
  6. L'opération est consignée dans un journal d'audit persistant pour la gouvernance.

## 1.4 Fonctionnalités du MVP (Équipe de 2 étudiants)

| N° | Fonctionnalité | Ce que l'utilisateur voit ou obtient | Priorité |
| :---: | :--- | :--- | :---: |
| **F1** | **Analyse SQL, Sanitisation PII & Diagnostic EXPLAIN** | Requête SQL sanitisée avec paramètres masqués (`:val_str_1`), Score de Santé (/100), détection des anti-patterns (Seq Scan, Sort Spill, Nested Loops, `SELECT *`) et explication pédagogique sans jargon. | Indispensable |
| **F2** | **Recommandation d'Index Composite & Simulation What-If** | Script DDL non-bloquant de production (`CREATE INDEX CONCURRENTLY IF NOT EXISTS ... INCLUDE (...)`), templates ORM (Django, SQLAlchemy, Prisma) et estimation mathématique du gain de coût et de taille disque (Mo) sans toucher au disque. | Indispensable |
| **F3** | **Assistant Text-to-SQL Sécurisé & Ancré au Schéma** | Traduction d'une question métier en français en requête SQL valide, garantie Zero-Hallucination via validation stricte sur le schéma (`Schema Guard`), clause `LIMIT` obligatoire et mode lecture seule strict. | Indispensable |
| **F4** | **Ingestion Slow Query Log & Traçabilité d'Audit** | Ingestion directe de fichiers de log PostgreSQL/MySQL avec tri des requêtes les plus coûteuses, tableau de bord de gouvernance avec métriques en temps réel et journal d'audit persistant SQLite. | Souhaitable |

## 1.5 Services et composants techniques

| Service ou composant | Rôle dans le projet | Technologie choisie | Pourquoi ce choix |
| :--- | :--- | :--- | :--- |
| **Modèle (LLM local & Cloud)** | Vulgarisation pédagogique et génération Text-to-SQL | Ollama (`qwen2.5-coder:1.5b`) + Cloud + Fallback déterministe | Confidentialité totale et exécution 100% hors-ligne gratuite sur CPU local, avec bascule sans crash. |
| **SGBD & Introspection** | Connexion en lecture seule et extraction de schéma | PostgreSQL 16, SQLite 3, `information_schema` | SGBD de référence en entreprise ; SQLite pour les démos légères autonomes. |
| **Moteur d'Audit & Cache** | Parseur AST, calcul de fingerprint, cache TTL | Python standard (`re`, `hashlib`, `sqlite3`) | Aucune dépendance lourde, performance instantanée (< 50 ms par audit). |
| **API REST** | Exposition des endpoints d'analyse et de simulation | FastAPI + Uvicorn | Documentation interactive Swagger OpenAPI native (`/docs`), sérialisation Pydantic v2. |
| **Interface Graphique** | Tableau de bord développeur interactif | HTML5 / Tailwind CSS CDN / Vanilla JS | Interface moderne responsive Dark Mode servie directement par l'API sans outil tiers. |
| **Conteneur & CI/CD** | Déploiement reproductible et scan des PRs | Docker, Docker Compose, GitHub Actions | Standardisation du déploiement et contrôle automatique des migrations SQL en CI. |

## 1.6 Hors périmètre
- Exécution automatique de modifications DDL en écriture directe sur la base de production (l'Agent est en Read-Only strict pour des raisons évidentes de sécurité).
- Administration matérielle et système du cluster SGBD.

## 1.7 Écart avec la fiche du catalogue
- Ajout d'un simulateur What-If (HypoPG virtuel) pour calculer le gain et la taille de l'index sans consommer de disque.
- Génération multi-ORM (Django, SQLAlchemy, Prisma).
- Scanner CI/CD intégré pour les Pull Requests.

