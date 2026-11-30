# Build stage
FROM python:3.11-slim

# Variables d'environnement pour optimiser l'exécution de Python dans Docker
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_HOME=/app

WORKDIR $APP_HOME

# Installation des dépendances système nécessaires
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Installation des dépendances Python
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copie du code source applicatif
COPY src/ ./src/
COPY cli.py .
COPY main.py .

# Création d'un utilisateur non-root pour respecter les bonnes pratiques de sécurité
RUN useradd -m -u 1000 dba_user && \
    chown -R dba_user:dba_user $APP_HOME

USER dba_user

# Exposition du port API / Dashboard
EXPOSE 8000

# Vérification de l'état de santé du conteneur (Healthcheck)
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Commande de démarrage par défaut : serveur API FastAPI
CMD ["uvicorn", "src.api.server:app", "--host", "0.0.0.0", "--port", "8000"]

