#!/usr/bin/env bash
# ====================================================================
# Script de Démarrage Rapide - Agent DBA Copilot
# ====================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "===================================================================="
echo " 🚀 DÉMARRAGE DE L'AGENT DBA COPILOT"
echo "===================================================================="

# 1. Vérification de l'environnement virtuel Python
if [ ! -d ".venv" ]; then
    echo "📦 Création de l'environnement virtuel .venv..."
    python3 -m venv .venv
    .venv/bin/pip install --upgrade pip
    .venv/bin/pip install -r requirements.txt
else
    echo "✔ Environnement virtuel .venv détecté."
fi

# 2. Vérification si un serveur tourne déjà sur le port 8000
if lsof -Pi :8000 -sTCP:LISTEN -t >/dev/null 2>&1 || ss -tuln | grep -q ":8000 " ; then
    echo "⚠️  Un service écoute déjà sur le port 8000."
    echo "   Pour l'arrêter : ./stop.sh"
    exit 1
fi

echo ""
echo "🌐 Lancement du serveur API FastAPI & Dashboard Web..."
echo "--------------------------------------------------------------------"
echo " 🖥️  Dashboard Interactif : http://localhost:8000"
echo " 📖 Swagger OpenAPI       : http://localhost:8000/docs"
echo " 🩺 Healthcheck           : http://localhost:8000/health"
echo "--------------------------------------------------------------------"
echo " Appuyez sur CTRL+C pour arrêter le serveur."
echo ""

exec .venv/bin/uvicorn src.api.server:app --host 0.0.0.0 --port 8000

