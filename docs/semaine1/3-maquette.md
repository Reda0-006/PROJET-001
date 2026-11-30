# Livrable 3 : Maquette Globale & Architecture

**Rédacteur** : Anass Lahmar   **Relecteur** : Reda Saadoune

## 3.1 Schéma d'architecture globale

```mermaid
flowchart TD
    subgraph Entrees["1. Interfaces & Entrées"]
        UI["🖥️ Dashboard Web (localhost:8000)"]
        CLI["💻 Interface CLI & Console REPL"]
        CI["⚙️ GitHub Actions CI/CD Scanner"]
        LOG["📄 Slow Query Log File"]
    end

    subgraph Securite["2. Passerelle de Sécurité"]
        SAN["🛡️ AST Sanitizer & Masquage PII"]
        FP["🔑 Calculateur de Fingerprint SHA-256"]
        GUARD["⛔ Garde-fous (Rejet DROP / DELETE)"]
    end

    subgraph MoteurIA["3. Cœur d'Analyse & IA"]
        EXPLAIN["🔍 ExplainAnalyzer (Anti-patterns)"]
        ADVISOR["⚡ IndexAdvisor (Règle B-Tree Composite)"]
        SIM["📊 HypoPG Simulator (Gain + Disque Mo)"]
        T2SQL["🪄 TextToSQLGenerator (RAG de Schéma)"]
        LLM["🧠 LLM Client (Ollama / Gemini / Fallback)"]
    end

    subgraph Donnees["4. Accès Données & Audit"]
        CONN["🔌 BaseDBConnector (Lecture Seule Stricte)"]
        CATALOG["📚 Cache Catalogue (information_schema)"]
        DB[(PostgreSQL / SQLite Target)]
        AUDIT[("📝 SQLite Audit Trail (dba_audit_trail.db)")]
    end

    %% Flux de données
    UI -->|Requête SQL brute / Question| SAN
    CLI -->|Commande terminal| SAN
    CI -->|Scan migrations SQL| SAN
    LOG -->|Parsing des logs lents| SAN

    SAN -->|Vérification sécurité| GUARD
    GUARD -->|Si destructif| UI
    SAN -->|Requête anonymisée| FP
    FP --> EXPLAIN
    FP --> T2SQL

    EXPLAIN -->|Plan JSON| ADVISOR
    ADVISOR -->|Colonnes sélectionnées| SIM
    T2SQL -->|Schéma validé| LLM
    T2SQL -->|Requête générée + LIMIT| UI

    ADVISOR -->|DDL non-bloquant + ORM| UI
    SIM -->|Gain prédit %| UI

    CATALOG <-->|Introspection schéma| CONN
    CONN <-->|SET SESSION READ ONLY| DB
    CATALOG --> T2SQL

    EXPLAIN --> AUDIT
    ADVISOR --> AUDIT
    SIM --> AUDIT
    AUDIT -->|Statistiques & KPI| UI
```

## 3.2 Légende du schéma
- **Entrées (F1, F3, F4)** : Dashboard Web moderne, terminal CLI interactif, scanner GitHub Actions ou import de slow query log.
- **Passerelle de Sécurité (F1)** : Masquage systématique PII (RGPD) et neutralisation des commandes destructives.
- **ExplainAnalyzer (F1)** : Détection des balayages complets et calcul du Score de Santé.
- **IndexAdvisor (F2)** : Conception de l'index composite ordonné (Égalités $\rightarrow$ Plages $\rightarrow$ Tris), colonnes couvrantes et DDL `CONCURRENTLY`.
- **HypoPG Simulator (F2)** : Modélisation mathématique du gain de coût et de l'empreinte disque B-Tree sans création physique.
- **TextToSQL & LLM (F3)** : Traduction en langage naturel ancrée au catalogue, validée par le `Schema Guard` avec clause `LIMIT` forcée.
- **Connecteur & Session Read-Only (F1, F3)** : Connexion sécurisée au SGBD avec verrouillage de session en lecture seule stricte.
- **Audit Trail (F4)** : Enregistrement persistant dans SQLite pour consultation et métriques de gouvernance.

## 3.3 Maquette des écrans

| Écran | Titre / Vue | Fonctionnalités couvertes | Action principale de l'utilisateur |
| :---: | :--- | :--- | :--- |
| **É1** | **Audit & Optimisation SQL** | F1, F2 | Coller du SQL (ou preset), lancer l'audit, visualiser le score de santé, consulter le DDL et copier les syntaxes ORM (Django/Prisma). |
| **É2** | **Journal des Requêtes Lentes** | F1, F4 | Coller un extrait de journal PostgreSQL/MySQL, extraire les requêtes les plus coûteuses et obtenir les index associés en un clic. |
| **É3** | **Assistant Text-to-SQL** | F3 | Saisir une question métier en français (ex: *"Top 10 clients par CA"*), générer le SQL sécurisé avec clause `LIMIT`. |
| **É4** | **Simulateur What-If** | F2 | Ajuster les curseurs de coût et volume pour visualiser instantanément l'accélération et la taille disque estimée. |
| **É5** | **Gouvernance & Audit Trail** | F4 | Consulter les 4 compteurs KPI (total, bloquées, validées, gain moyen) et le tableau chronologique des audits passés. |

## 3.4 Parcours utilisateur principal
1. Le développeur accède à `http://localhost:8000` (Écran 1).
2. Il colle une requête SQL lente ou clique sur le preset **"⚡ Requête Lente"**.
3. Il clique sur **"Lancer l'Audit & Optimisation"** :
   - L'écran affiche la requête sanitisée (PII obfusquées) et le Score de Santé (65/100).
   - L'anomalie critique (*Full Table Scan sur 248 000 lignes*) est explicitée avec sa solution.
   - La boîte d'indexation affiche le DDL `CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_...`.
   - Le développeur clique sur le bouton **Django** ou **Prisma** pour copier directement la syntaxe adaptée à son projet.
4. Le développeur se rend sur l'onglet **Gouvernance** (Écran 5) pour constater que son analyse est historisée avec son gain prédit (+98%).

