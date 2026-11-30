# -*- coding: utf-8 -*-
"""
Serveur API REST FastAPI (Partie 7 : Exposition des Services).
Expose les fonctionnalités d'audit SQL, d'analyse EXPLAIN, de Text-to-SQL
et de simulation d'index virtuels sous forme d'endpoints documentés Swagger / OpenAPI.
"""

import os
from pathlib import Path
from typing import Dict, Any

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

HTML_DASHBOARD_PATH = Path(__file__).parent / "templates" / "index.html"

from .models import (
    HealthResponse,
    AnalyzeQueryRequest,
    AnalyzeQueryResponse,
    TextToSQLRequest,
    TextToSQLResponse,
    SimulateIndexRequest,
    SimulateIndexResponse,
    SlowLogRequest
)
from ..agent import DBAgent
from ..simulator.hypopg_simulator import HypoPGSimulator
from ..audit.logger import AuditLogger

audit_logger = AuditLogger()

app = FastAPI(
    title="DBA Copilot Agent API",
    description="API REST d'optimisation de bases de données, d'analyse de plans d'exécution et de Text-to-SQL sécurisé.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configuration CORS pour intégrations Web / Plugins IDE
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Instance partagée de l'Agent DBA
agent_instance = DBAgent(dialect="postgresql")

@app.get("/", response_class=HTMLResponse, tags=["Dashboard"])
def get_dashboard():
    """Interface graphique (Dashboard Web) de l'Agent DBA Copilot."""
    if HTML_DASHBOARD_PATH.exists():
        return HTMLResponse(content=HTML_DASHBOARD_PATH.read_text(encoding="utf-8"))
    return HTMLResponse(content="<h1>Dashboard introuvable</h1>", status_code=404)

@app.get("/health", response_model=HealthResponse, tags=["Observabilité"])
def health_check():
    """Vérifie la disponibilité du service."""
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        service="DBA Copilot Agent API"
    )

@app.post("/api/v1/analyze", response_model=AnalyzeQueryResponse, tags=["Analyse & Optimisation"])
def analyze_sql_query(payload: AnalyzeQueryRequest):
    """
    Analyse une requête SQL :
    1. Contrôle de sécurité & masquage des constantes sensibles (PII).
    2. Diagnostic du plan EXPLAIN (si fourni).
    3. Recommandation d'indexation composite ordonnée avec DDL non-bloquant.
    4. Simulation mathématique du gain de coût et empreinte disque.
    """
    agent = DBAgent(dialect=payload.dialect)
    report = agent.analyze_query(raw_sql=payload.query, explain_plan=payload.explain_plan)

    # Traçabilité & Audit Trail
    sim_gain = None
    rec_ddl = None
    if report.get("index_recommendation") and report["index_recommendation"].get("simulation"):
        sim_gain = report["index_recommendation"]["simulation"].get("gain_percent")
        rec_ddl = report["index_recommendation"].get("ddl")
    health = report.get("explain_diagnosis", {}).get("health_score") if report.get("explain_diagnosis") else None
    
    audit_logger.log_event(
        user_id="api_client",
        fingerprint=report.get("fingerprint") or "n/a",
        action_status=report.get("status", "UNKNOWN"),
        health_score=health,
        recommended_ddl=rec_ddl,
        simulated_gain_percent=sim_gain,
        details={"query_snippet": payload.query[:200]}
    )

    if report.get("status") == "BLOCKED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "status": "BLOCKED",
                "message": report.get("message"),
                "reasons": report.get("reasons")
            }
        )

    return report

@app.post("/api/v1/analyze/slowlog", tags=["Analyse & Optimisation"])
def analyze_slow_query_log(payload: SlowLogRequest):
    """
    Ingère un journal de requêtes lentes (PostgreSQL ou MySQL),
    identifie les requêtes les plus coûteuses et génère les index correspondants.
    """
    agent = DBAgent(dialect=payload.dialect)
    return agent.analyze_slow_query_log(payload.log_content, max_queries=payload.limit)

@app.post("/api/v1/generate/sql", response_model=TextToSQLResponse, tags=["Text-to-SQL"])
def generate_sql_from_prompt(payload: TextToSQLRequest):
    """
    Convertit une question métier en requête SQL avec :
    - Ancrage strict sur le dictionnaire de schéma (Zéro Hallucination).
    - Garde-fous de lecture seule et clause LIMIT obligatoire.
    """
    agent = DBAgent(dialect=payload.dialect, schema_context=payload.schema_override)
    res = agent.ask(payload.prompt)
    return res

@app.post("/api/v1/simulate", response_model=SimulateIndexResponse, tags=["Simulation What-If"])
def simulate_index_impact(payload: SimulateIndexRequest):
    """
    Calcule le différentiel de coût mathématique (What-If) et l'empreinte disque B-Tree
    sans créer physiquement d'index sur la base de données.
    """
    sim = HypoPGSimulator.simulate_cost_differential(
        current_cost=payload.current_cost,
        table_rows=payload.table_rows,
        has_equality=payload.has_equality
    )
    size = HypoPGSimulator.estimate_index_size(
        table_rows=payload.table_rows,
        column_types=payload.column_types
    )
    return {
        "simulation": sim,
        "estimated_size": size
    }

@app.get("/api/v1/audit/logs", tags=["Audit & Gouvernance"])
def get_audit_logs(limit: int = 50):
    """
    Retourne l'historique d'audit des requêtes analysées et les métriques de gouvernance globale.
    """
    return {
        "summary": audit_logger.export_summary(),
        "recent_events": audit_logger.get_recent_logs(limit=limit)
    }


