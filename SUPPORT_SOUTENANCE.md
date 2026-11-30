# 🎯 Trame Complète des Diapositives (Slides de Soutenance)
## Projet : Agent Intelligent d'Optimisation de Base de Données (DBA Copilot)

Ce document fournit la structure exacte, le texte et les arguments visuels pour vos diapositives (PowerPoint, Google Slides ou Marp) lors de votre passage devant le jury.

---

### Slide 1 : Titre & Introduction
- **Titre** : DBA Copilot Agent
- **Sous-titre** : Assistant Intelligent d'Optimisation de Base de Données, Analyse EXPLAIN & Text-to-SQL Sécurisé
- **Présenté par** : [Votre Nom / Prénom]
- **Date** : [Date du jour / Novembre 2026]
- **Mots-clés** : PostgreSQL, AST Parsing, Indexation Composite B-Tree, RAG Zero-Hallucination, CI/CD, RGPD.

---

### Slide 2 : La Problématique Métier
- **Le constat en production** :
  - 70% des pannes applicatives et lenteurs proviennent d'une surcharge de la base de données.
  - Le fossé Développeur vs DBA : les développeurs livrent des requêtes sans plan d'indexation adapté ; les DBA sont appelés en urgence pour éteindre le feu.
  - La complexité des plans `EXPLAIN ANALYZE` (arbres d'exécution denses, coûts I/O, algorithmes de hachage et jointures imbriquées).
  - Le danger des modifications en production : un simple `CREATE INDEX` bloque les écritures (`ShareLock`) et cause une indisponibilité applicative.

---

### Slide 3 : Les Objectifs & Spécifications du Projet
- **Quatre piliers fondamentaux** :
  1. **Sécurité & Confidentialité** : Masquage systématique des PII (RGPD) et neutralisation des requêtes destructives.
  2. **Diagnostic & Recommandation** : Détection des goulots (Full Table Scan, Sort Spill) et génération de DDL non-bloquant (`CONCURRENTLY`).
  3. **Simulation What-If (HypoPG)** : Évaluation mathématique du gain et de l'empreinte disque avant toute modification physique.
  4. **Accessibilité & Intégration** : Assistant Text-to-SQL ancré au schéma, pipeline CI/CD automatisé et Dashboard Web.

---

### Slide 4 : Architecture Globale du Système
*(Insérer le schéma de flux ci-dessous)*

```text
               ┌───────────────────────────────┐
               │    Entrées Utilisateurs       │
               │ (Web Dashboard / CLI / CI-CD) │
               └──────────────┬────────────────┘
                              │
                              ▼
               ┌───────────────────────────────┐
               │   Passerelle de Sécurité      │
               │ (Sanitizer PII + AST Guard)   │
               └──────────────┬────────────────┘
                              │
               ┌──────────────┴────────────────┐
               ▼                               ▼
  ┌─────────────────────────┐     ┌─────────────────────────┐
  │  Moteur EXPLAIN         │     │ Moteur Text-to-SQL      │
  │  & Détecteur d'Anomalies│     │ (RAG & Schema Guard)    │
  └────────────┬────────────┘     └────────────┬────────────┘
               │                               │
               ▼                               │
  ┌─────────────────────────┐                  │
  │ Index Advisor Composite │                  │
  │ (Égalité -> Plage -> Tri│                  │
  └────────────┬────────────┘                  │
               │                               │
               ▼                               │
  ┌─────────────────────────┐                  │
  │ Simulateur HypoPG       │                  │
  │ (Gain + Empreinte Mo)   │                  │
  └────────────┬────────────┘                  │
               │                               │
               └──────────────┬────────────────┘
                              │
                              ▼
               ┌───────────────────────────────┐
               │   Audit Trail & Gouvernance   │
               │      (SQLite Persistant)      │
               └───────────────────────────────┘
```

---

### Slide 5 : Sécurité en Profondeur (3 Niveaux)
- **Niveau 1 : Analyse Syntaxique (Code)**
  - Détection regex et motifs AST des instructions interdites : `DROP`, `TRUNCATE`, `ALTER DROP`, `DELETE / UPDATE` sans clause `WHERE`.
- **Niveau 2 : Anonymisation des Données (RGPD)**
  - Masquage des littéraux (`'client@email.com'` $\rightarrow$ `:val_str_1`) et calcul d'un hash SHA-256 unique (Fingerprint).
- **Niveau 3 : Isolation SGBD (Session DB)**
  - Verrouillage obligatoire de la session SGBD en lecture seule stricte :
    `SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY;`

---

### Slide 6 : L'Algorithme d'Indexation Composite (Advisor)
- **La règle d'or théorique de l'index B-Tree** :
  1. **Colonnes d'Égalité (`=`) en premier** : Réduit immédiatement l'espace de recherche au plus petit sous-arbre.
  2. **Colonnes de Plage (`>`, `<`, `BETWEEN`) ensuite** : Filtre sur un segment continu de l'index.
  3. **Colonnes de Tri (`ORDER BY`) en dernier** : Permet au moteur de lire les données déjà triées sans effectuer de tri mémoire/disque (`Sort Spill`).
- **Support Multi-ORM** :
  - Génération SQL DDL (`CREATE INDEX CONCURRENTLY IF NOT EXISTS ... INCLUDE (...)`)
  - Traduction immédiate pour les frameworks : **Django**, **SQLAlchemy**, **Prisma**.

---

### Slide 7 : Simulation Virtuelle What-If (HypoPG)
- **Pourquoi simuler ?**
  - Éviter la saturation du stockage (Write Amplification).
  - Évaluer le retour sur investissement avant de bloquer des ressources.
- **Formulation mathématique** :
  $$\text{Gain} = \frac{\text{Coût Séquentiel} - \text{Coût B-Tree}}{\text{Coût Séquentiel}} \times 100$$
  $$\text{Coût B-Tree} \approx 2.0 + (\log_2(N) \times 0.25) + (\text{rows\_output} \times 0.05)$$
- **Résultat** : Prédiction instantanée du gain de performance (généralement **+85% à +99%**) et de l'empreinte disque en Mo.

---

### Slide 8 : Moteur Text-to-SQL & Zero-Hallucination
- **Le piège des LLM classiques** :
  - Inventent des tables et colonnes imaginaires (`hallucinations`).
  - Peuvent générer des requêtes `DELETE` ou des jointures cartésiennes géantes.
- **Notre solution (Defense-in-Depth)** :
  1. **Ancrage Schéma (RAG)** : Introspection dynamique du dictionnaire `information_schema`.
  2. **Schema Guard** : Validation stricte que chaque table et colonne existe réellement avant validation.
  3. **Garde-fous** : Injection automatique et obligatoire de la clause `LIMIT 10..50` et restriction stricte au `SELECT`.
  4. **Support LLM Local** : 100% compatible Ollama (`qwen2.5-coder`, `llama3.2`) sans aucune clé API requise.

---

### Slide 9 : Démonstration en Direct (Live Demo)
*(Moment de basculer sur l'écran de démo)*
1. **Dashboard Web (`http://localhost:8000`)** :
   - Audit d'une requête lente $\rightarrow$ Recommandation d'index $\rightarrow$ Snippets Django/Prisma.
   - Tentative d'injection $\rightarrow$ Interception et alerte de sécurité rouge.
   - Text-to-SQL $\rightarrow$ Génération ancrée au schéma.
2. **Mesure Réelle sur Terminal (`benchmark.py`)** :
   - Exécution sur **100 000 lignes réelles**.
   - Gains mesurés de **+81.4% à +99.6%** (accélération jusqu'à **x269**).

---

### Slide 10 : Intégration CI/CD & Démarche DevOps
- **Pipeline GitHub Actions (`.github/workflows/dba_check.yml`)** :
  - Scanne automatiquement chaque Pull Request modifiant des fichiers `.sql`.
  - Analyse les plans d'exécution potentiels.
  - Dépose un rapport Markdown structuré en commentaire de la PR.
  - Bloque le merge (Exit Code 1) si une régression de performance majeure ou une commande destructive est détectée.

---

### Slide 11 : Résultats & Validation Technique
- **Couverture de tests d'intégration** : **100% de réussite (6/6 suites validées)** sur les 8 parties du cahier des charges.
- **Performances constatées** :
  - Réduction de temps de réponse de **34.03 ms à 0.13 ms** sur les tris massifs.
  - Temps de diagnostic inférieur à **50 millisecondes**.
- **Indépendance opérationnelle** : Fonctionne hors-ligne, sur CPU local standard (Core i5, 14 Go RAM), conteneurisable sous Docker.

---

### Slide 12 : Conclusion & Perspectives
- **Bilan** : Une solution complète, sécurisée et directement utilisable en production pour rapprocher développeurs et administrateurs de bases de données.
- **Perspectives d'évolution** :
  - Écoute continue des logs SGBD en streaming (*Slow Query Log Watcher*).
  - Conseils de partitionnement horizontal de tables massives (*Declarative Table Partitioning*).
  - Extension au Cloud managé (AWS RDS / GCP Cloud SQL).

---

### ❓ Questions & Réponses (Diapositive finale)
- *"Merci pour votre attention. Place aux questions du jury."*

