# 📄 Fiche Mémo Rapide (Anti-Sèche pour la Soutenance)
## À garder sous les yeux pendant l'examen devant le jury

---

### ⌨️ 1. Commandes Terminal à Taper le Jour J

```bash
cd /home/reda/Bureau/deploiment-rrr/deploiment

# 1. Lancer l'interface web et le serveur API
./start.sh
# -> Ouvrir http://localhost:8000 dans le navigateur

# 2. Prouver au jury que 100% des tests sont validés (6/6)
.venv/bin/python run_all_tests.py

# 3. Lancer le Benchmark réel sur 100 000 lignes (+81% à +99% de gain)
.venv/bin/python benchmark.py

# 4. Ouvrir la console REPL si le jury vous donne une requête personnalisée
.venv/bin/python cli.py interactive

# 5. Arrêter le serveur à la fin de la séance
./stop.sh
```

---

### 📊 2. Chiffres Clés à Citer de Mémoire

- **Volume de test benchmark** : 100 000 lignes réelles.
- **Accélération constatée** :
  - Filtre composite : **+81.4%** (de 17.2 ms à 3.2 ms).
  - Multi-colonnes : **+93.3%** (de 4.8 ms à 0.33 ms).
  - Tri massif : **+99.6%** (de 34.0 ms à 0.13 ms $\rightarrow$ **accélération x269**).
- **Validation CI/CD** : 6 suites de tests / 6 validées (**100% de succès**).
- **Délai d'analyse de l'Agent** : Moins de 50 ms.

---

### 🛡️ 3. Mots-Clés Techniques à Employer

| Notions à prononcer | Pourquoi le jury aime ça |
| :--- | :--- |
| **"Défense en profondeur (Defense in Depth)"** | Prouve que la sécurité n'est pas qu'un mot : 3 barrières indépendantes (AST regex, anonymisation PII, session DB read-only). |
| **"Index B-Tree composite ordonné"** | Justifie la règle mathématique : Égalité d'abord, Plage ensuite, Tri en dernier. |
| **"DDL Non-Bloquant (`CONCURRENTLY`)"** | Démontre la culture de la production : un simple `CREATE INDEX` bloque l'appli (`ShareLock`). |
| **"Zero-Hallucination & RAG de Schéma"** | Explique comment l'Agent empêche le LLM d'inventer des colonnes ou tables imaginaires. |
| **"Write Amplification"** | Montre que vous connaissez le revers de la médaille : trop d'index ralentit les `INSERT/UPDATE`, d'où la simulation d'empreinte disque avec HypoPG. |

---

### 🚨 4. Que faire en cas d'imprévu ?

- **Si le réseau/Wifi coupe** : L'Agent bascule instantanément sur son **moteur déterministe interne** ou sur votre **LLM local (Ollama)** sans jamais planter ni dépendre d'Internet.
- **Si le port 8000 est occupé** : Lancez `./stop.sh` puis `./start.sh`.
- **Si le jury demande : "Testez cette requête : `DROP DATABASE ...;`"** : Tapez-la directement dans l'onglet 1 ou dans la console `cli.py interactive` $\rightarrow$ Montrez l'interception immédiate et le statut `BLOCKED`.

