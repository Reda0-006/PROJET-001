# Livrable 2 : Dataset & Données de Référence

**Rédacteur** : Reda Saadoune   **Relecteur** : Anass Lahmar

## 2.1 Description

| Rubrique | Réponse |
| :--- | :--- |
| **Nom et source** | Jeu d'évaluation e-commerce synthétique & journal de requêtes lentes réel (`ecommerce_db`, `benchmark_data.db`, `sample_slow_queries.log`). |
| **Producteur ou propriétaire** | Généré de manière déterministe et reproductible par l'équipe via `docker/init_db.sql` et `benchmark.py`. |
| **Volume** | **100 000 enregistrements réels** dans la table de benchmark (`transactions`), 1 000 clients et 5 000 commandes dans le schéma PostgreSQL initial. Échantillon de log de 4 requêtes types (< 1 Mo dans Git). |
| **Format et structure** | Base SQLite (`.db`), script d'initialisation SQL DDL (`.sql`), journal texte PostgreSQL (`.log`). Tables clés : `customers`, `orders`, `transactions`, `vouchers`. |
| **Langue et période** | Données et requêtes en français et anglais. Période simulée : 2021 à 2026. |
| **Licence et droits d'usage** | Licence Creative Commons CC0 / Domaine Public (données synthétiques créées pour le projet, sans droits tiers). |
| **Données personnelles & traitement** | **Aucune donnée personnelle réelle**. Noms génériques (`Client 1`, `Dupont`) et e-mails fictifs (`user_X@ecommerce.com`). Masquage PII systématique. |
| **Emplacement des données complètes** | Échantillon léger dans `data/sample/` et `sample_slow_queries.log`. Base complète générée en 1.1 s via `benchmark.py` et disponible sur Google Drive : https://drive.google.com/drive/folders/1jpWmh4Tt0MMeboe2jGbg2LwntDAyCFkc?usp=drive_link |

## 2.2 Qualité constatée sur l'échantillon
Les distributions des données reproduisent des conditions réelles de production : statuts équilibrés, montants continus de 5 € à 3 500 €, zéro valeur corrompue, volume de 100 000 lignes suffisant pour contraindre le planificateur SGBD.

## 2.3 Justification par rapport aux fonctionnalités

| Fonctionnalité | Données utilisées | En quoi elles suffisent |
| :--- | :--- | :--- |
| **F1 (Analyse EXPLAIN)** | Schéma de 100 000 lignes de transactions et extrait de log PostgreSQL | Permet de déclencher de véritables balayages séquentiels mesurables (coût > 15 000) et des déversements de tri en mémoire. |
| **F2 (Index Advisor)** | Requêtes avec filtres composites (`WHERE pays = 'France' AND montant > 1500`) | Permet de vérifier la validité de l'ordre composite des clés et de constater un gain empirique mesuré supérieur à +80%. |
| **F3 (Text-to-SQL)** | Dictionnaire relationnel `customers` $\leftrightarrow$ `orders` | Permet d'ancrer le prompt au schéma réel, de tester des jointures avec agrégations (`GROUP BY`, `SUM`) et de valider le blocage anti-hallucination. |
| **F4 (Slow Query Log)** | Fichier `sample_slow_queries.log` avec durées réelles (820 ms à 12 500 ms) | Permet de tester l'extraction regex, le classement par durée décroissante et l'audit automatique par lot. |

## 2.4 Alternative de repli
Jeux de données relationnels standards libres **Pagila / Sakila** ou **Chinook Database** pour PostgreSQL/SQLite.

## 2.5 Jeu de test
Le protocole de validation repose sur **25 cas de test unitaires et d'intégration** automatisés à 100% dans la suite `run_all_tests.py` (6/6 suites réussies).

