#!/usr/bin/env bash
# ====================================================================
# Script d'Arrêt - Agent DBA Copilot
# ====================================================================

echo "Arrêt des instances de l'Agent DBA Copilot..."

# Recherche et arrêt des processus écoutant sur le port 8000
PIDS=$(lsof -ti:8000 2>/dev/null || fuser 8000/tcp 2>/dev/null || pgrep -f "uvicorn src.api.server:app" || true)

if [ -n "$PIDS" ]; then
    echo "Arrêt du processus PID: $PIDS"
    kill $PIDS 2>/dev/null || true
    sleep 1
    # Force kill si nécessaire
    kill -9 $PIDS 2>/dev/null || true
    echo "✔ Serveur arrêté avec succès. Port 8000 libéré."
else
    echo "ℹ️  Aucun processus actif détecté sur le port 8000."
fi

