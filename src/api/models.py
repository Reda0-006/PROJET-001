# -*- coding: utf-8 -*-
"""
Modèles Pydantic pour l'API REST FastAPI (Partie 7).
Définit la validation des entrées et les schémas de sortie pour Swagger / OpenAPI.
"""

from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional

class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str = "1.0.0"
    service: str = "DBA Copilot Agent API"

class AnalyzeQueryRequest(BaseModel):
    query: str = Field(..., description="Requête SQL brute à analyser", example="SELECT id, email FROM users WHERE pays = 'France' AND score > 100 ORDER BY date_inscr DESC LIMIT 10;")
    dialect: str = Field(default="postgresql", description="Dialecte SGBD cible (postgresql, mysql, sqlite)")
    explain_plan: Optional[Dict[str, Any]] = Field(default=None, description="Plan EXPLAIN JSON optionnel")

class DiagnosticItem(BaseModel):
    severity: str
    code: str
    component: str
    message: str
    action: str

class SimulationMetrics(BaseModel):
    current_cost: float
    simulated_cost: float
    gain_percent: float
    speedup_factor: float
    confidence: str
    recommendation: str

class IndexSizeEstimate(BaseModel):
    estimated_bytes: int
    estimated_kb: float
    estimated_mb: float
    total_pages: int
    impact_assessment: str

class IndexRecommendation(BaseModel):
    has_recommendation: bool
    table: Optional[str] = None
    index_name: Optional[str] = None
    ordered_columns: Optional[List[str]] = None
    ddl: Optional[str] = None
    orm_templates: Optional[Dict[str, str]] = None
    safety_note: Optional[str] = None
    simulation: Optional[SimulationMetrics] = None
    estimated_size: Optional[IndexSizeEstimate] = None

class AnalyzeQueryResponse(BaseModel):
    status: str
    fingerprint: Optional[str] = None
    sanitized_sql: Optional[str] = None
    extracted_parameters_count: Optional[int] = None
    explain_diagnosis: Optional[Dict[str, Any]] = None
    human_explanation: Optional[str] = None
    index_recommendation: Optional[IndexRecommendation] = None
    message: Optional[str] = None
    reasons: Optional[List[str]] = None

class TextToSQLRequest(BaseModel):
    prompt: str = Field(..., description="Question métier en langage naturel", example="Quels sont les 10 meilleurs clients par chiffre d'affaires ?")
    dialect: str = Field(default="postgresql", description="Dialecte SQL souhaité")
    schema_override: Optional[Dict[str, List[str]]] = Field(default=None, description="Schéma personnalisé optionnel")

class TextToSQLResponse(BaseModel):
    status: str
    prompt: str
    generated_sql: Optional[str] = None
    dialect: str
    tables_involved: Optional[List[str]] = None
    safety_checks: Optional[Dict[str, bool]] = None
    message: Optional[str] = None

class SimulateIndexRequest(BaseModel):
    current_cost: float = Field(..., description="Coût initial avant indexation", example=18450.0)
    table_rows: int = Field(..., description="Nombre estimé de lignes de la table", example=250000)
    has_equality: bool = Field(default=True, description="La requête contient-elle un filtre d'égalité stricte ?")
    column_types: Optional[List[str]] = Field(default=["integer", "varchar"], description="Types des colonnes indexées")

class SimulateIndexResponse(BaseModel):
    simulation: SimulationMetrics
    estimated_size: IndexSizeEstimate

class SlowLogRequest(BaseModel):
    log_content: str = Field(..., description="Contenu texte brut du journal des requêtes lentes")
    dialect: str = Field(default="postgresql", description="Dialecte SGBD cible (postgresql, mysql)")
    limit: int = Field(default=5, description="Nombre de requêtes les plus lentes à auditer")


