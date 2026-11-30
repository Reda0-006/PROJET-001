# Livrable 4 : Pipeline des Tâches Prévues

**Consolidateur** : Reda Saadoune   **Relecteur** : Anass Lahmar

## 4.1 Liste des tâches détaillées

| ID | Tâche | Fonctionnalité | Responsable | Dépend de | Semaine | Terminée quand ? (Critère vérifiable) |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| **T1** | Initialisation dépôt, structure Clean Architecture, environnement virtuel et connecteur SQLite | Socle | Reda Saadoune | - | 1 | Environnement `.venv` fonctionnel et lecture du schéma SQLite opérationnelle. |
| **T2** | Conception de l'AST Sanitizer, masquage PII et calcul de Fingerprint SHA-256 | F1 | Anass Lahmar | T1 | 1 | 100% des constantes masquées et tests unitaires de sanitisation validés. |
| **T3** | Développement du moteur d'analyse des plans EXPLAIN et calcul du Score de Santé | F1 | Anass Lahmar | T2 | 2 | Détection effective des `Seq Scan`, `Sort Spill` et `Nested Loops` sur plan JSON. |
| **T4** | Moteur de recommandation d'index composite ordonné et DDL non-bloquant (`CONCURRENTLY`) | F2 | Reda Saadoune | T3 | 2 | Génération valide de l'ordre (Égalité $\rightarrow$ Plage $\rightarrow$ Tri) et DDL PostgreSQL/MySQL. |
| **T5** | Simulateur virtuel What-If (HypoPG) et formule d'estimation d'empreinte disque B-Tree | F2 | Reda Saadoune | T4 | 2 | Calcul instantané du différentiel de coût (+80% à +99%) et de la taille Mo sans écriture disque. |
| **T6** | Moteur Text-to-SQL avec RAG de schéma, validation Zero-Hallucination et clause `LIMIT` | F3 | Anass Lahmar | T1, T2 | 3 | Génération SQL valide avec blocage systématique en cas de table inexistante. |
| **T7** | Serveur API REST FastAPI, Dashboard Web interactif et CLI REPL interactif | F1, F2, F3 | Anass Lahmar | T3, T4, T6 | 3 | Endpoints `/docs` accessibles et Dashboard Web fonctionnel sur `http://localhost:8000`. |
| **T8** | Ingestion des Slow Query Logs, table d'audit SQLite et pipeline CI/CD GitHub Actions | F4 | Reda Saadoune | T3, T7 | 3 | Logs PostgreSQL/MySQL analysés et PRs GitHub auditées avec rapport Markdown. |
| **T9** | Banc de benchmark réel sur 100 000 lignes et consolidation de la suite complète de tests | Qualité | Reda Saadoune | T4, T5, T8 | 4 | Exécution de `benchmark.py` avec gains réels mesurés et 6/6 suites de tests validées (100%). |
| **T10** | Rédaction du support de soutenance, fiche mémo, documentation et gel du code | Restitution | Anass Lahmar | T7, T9 | 4 | Dossier complet, slides finalisées et répétition générale de la démonstration. |

## 4.2 Jalons hebdomadaires

| Semaine | Jalon démontrable | Tâches associées |
| :---: | :--- | :--- |
| **Semaine 1** | Cadrage validé, dépôt initialisé, connecteur SGBD et prototype de sanitisation PII | T1, T2 |
| **Semaine 2** | Moteur d'analyse EXPLAIN, algorithme d'indexation composite et simulateur What-If | T3, T4, T5 |
| **Semaine 3** | MVP complet : API FastAPI, Dashboard Web, Text-to-SQL, Slow Query Log et CI/CD | T6, T7, T8 |
| **Semaine 4** | Benchmark sur 100 000 lignes, tests validés à 100%, documentation et soutenance | T9, T10 |

## 4.3 Vue chronologique (Diagramme de Gantt)

```mermaid
gantt
    dateFormat YYYY-MM-DD
    title Calendrier et Déroulement du Projet DBA Copilot (4 Semaines)

    section Semaine 1 : Socle
    T1 Init Dépôt, SGBD & SQLite (Reda)         :t1, 2026-11-10, 3d
    T2 Sanitizer AST & Masquage PII (Anass)      :t2, 2026-11-11, 3d

    section Semaine 2 : Diagnostic & Index
    T3 Analyseur EXPLAIN & Santé (Anass)         :t3, 2026-11-16, 3d
    T4 Advisor Index Composite & DDL (Reda)      :t4, 2026-11-17, 3d
    T5 Simulateur What-If HypoPG (Reda)          :t5, 2026-11-19, 2d

    section Semaine 3 : Interfaces & IA
    T6 Moteur Text-to-SQL & Schema Guard (Anass) :t6, 2026-11-23, 3d
    T7 API FastAPI, Dashboard & CLI (Anass)      :t7, 2026-11-24, 3d
    T8 Slow Query Log, Audit & CI/CD (Reda)      :t8, 2026-11-25, 3d

    section Semaine 4 : Validation & Soutenance
    T9 Benchmark 100k lignes & Tests (Reda)      :t9, 2026-11-30, 2d
    T10 Documentation & Soutenance (Anass)       :t10, 2026-12-01, 2d
```

## 4.4 Chemin critique et charge

- **Chemin critique** : `T1` $\rightarrow$ `T2` $\rightarrow$ `T3` $\rightarrow$ `T4` $\rightarrow$ `T7` $\rightarrow$ `T9`.
- **Répartition équilibrée de la charge** :
  - **Anass Lahmar** : T2 (2j) + T3 (2j) + T6 (2j) + T7 (2j) + T10 (1j) = **9 jours de charge**.
  - **Reda Saadoune** : T1 (2j) + T4 (2j) + T5 (2j) + T8 (2j) + T9 (1.5j) = **9.5 jours de charge**.
  - **Écart de charge** : **0.5 jour** (parfaitement conforme au critère de tolérance d'écart < 2 jours).

