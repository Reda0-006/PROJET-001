# -*- coding: utf-8 -*-
"""
Banc de Test - IA GÉNÉRATIVE & IA TEXTUELLE (NLP / RAG / AST / AGENTS).
Valide :
1. Le RAG de schéma (top-k tables sur un grand schéma + Few-Shot dynamique).
2. La validation AST complète via sqlglot (CTE WITH, tables, colonnes, lecture seule, multi-statements).
3. Les sorties structurées Pydantic v2 (StructuredSQLResponse).
4. La boucle agentique d'auto-correction (Reflexion) lorsqu'un LLM hallucine au premier essai.
"""

from src.core.rag_retriever import SchemaRAGRetriever
from src.core.sql_ast_guard import SQLASTGuard
from src.core.text2sql import TextToSQLGenerator, StructuredSQLResponse
from src.core.llm_client import LLMClient


class MockSelfCorrectingLLM(LLMClient):
    """LLM simulé qui hallucine une colonne au 1er essai puis se corrige au 2e essai."""

    def __init__(self):
        super().__init__(provider="deterministic_fallback")
        self.calls = 0

    def complete_structured(self, system_prompt, user_prompt, response_model, temperature=0.0):
        self.calls += 1
        if self.calls == 1:
            return response_model.model_validate(
                {
                    "sql": "SELECT id, colonne_imaginaire FROM users LIMIT 10;",
                    "explanation": "Première tentative contenant une colonne hallucinée.",
                    "confidence": 0.62,
                }
            )
        # Vérifie que le feedback AST a bien été transmis dans le prompt de correction
        assert "colonne_imaginaire" in user_prompt
        return response_model.model_validate(
            {
                "sql": "SELECT id, email, full_name FROM users WHERE is_active = TRUE LIMIT 10;",
                "explanation": "Requête corrigée après retour du garde-fou AST.",
                "confidence": 0.94,
            }
        )


def run_tests():
    print("=" * 72)
    print(" VALIDATION : IA GÉNÉRATIVE & TEXTUELLE (RAG + AST sqlglot + AGENTS)")
    print("=" * 72)

    large_schema = {
        "users": ["id", "email", "full_name", "created_at", "is_active", "country"],
        "orders": ["id", "user_id", "amount", "status", "created_at"],
        "order_items": ["id", "order_id", "product_id", "quantity", "unit_price"],
        "products": ["id", "name", "category_id", "price", "stock_qty"],
        "categories": ["id", "label", "parent_id"],
        "vouchers": ["id", "code", "discount_pct", "expires_at"],
        "shipments": ["id", "order_id", "carrier", "tracking_number", "shipped_at"],
        "support_tickets": ["id", "user_id", "subject", "priority", "opened_at"],
        "audit_logs": ["id", "actor", "action", "created_at"],
        "warehouses": ["id", "city", "capacity"],
    }

    # ------------------------------------------------------------------
    # Test 1 : RAG de schéma (sélection top-k sur 10 tables) + Few-Shot
    # ------------------------------------------------------------------
    print("\n[TEST 1] RAG de schéma (top-k) & Few-Shot dynamique...")
    retriever = SchemaRAGRetriever(schema=large_schema)
    sub_schema, scores = retriever.retrieve_schema(
        "Quels produits ont un stock faible ?", top_k=2
    )
    print(f" -> Backend embeddings : {retriever.embedding_backend}")
    print(f" -> Tables sélectionnées ({len(sub_schema)}/{len(large_schema)}) : {list(sub_schema.keys())}")
    assert "products" in sub_schema
    assert len(sub_schema) < len(large_schema)

    few_shots = retriever.retrieve_few_shots(
        "Quels produits ont un stock faible ?", top_k=2
    )
    print(f" -> Exemples Few-Shot récupérés : {len(few_shots)}")
    assert len(few_shots) >= 1
    assert "products" in few_shots[0]["sql"].lower()
    print(" -> Validation Test 1 (RAG) : OK.")

    # ------------------------------------------------------------------
    # Test 2 : AST Guard sqlglot (CTE valide, colonne hallucinée, écriture)
    # ------------------------------------------------------------------
    print("\n[TEST 2] Garde-fou AST sqlglot (CTE, colonnes, multi-statements)...")
    cte_sql = (
        "WITH top_orders AS ("
        "  SELECT user_id, SUM(amount) AS total_ca FROM orders WHERE status = 'PAID' GROUP BY user_id"
        ") "
        "SELECT u.full_name, t.total_ca FROM users u JOIN top_orders t ON t.user_id = u.id "
        "ORDER BY t.total_ca DESC LIMIT 5;"
    )
    res_cte = SQLASTGuard.validate(cte_sql, large_schema, dialect="postgresql")
    assert res_cte["is_safe"] is True, f"CTE valide refusée : {res_cte['errors']}"
    assert res_cte["has_cte"] is True

    bad_col_sql = "SELECT u.id, u.salaire_secret FROM users u LIMIT 10;"
    res_col = SQLASTGuard.validate(bad_col_sql, large_schema, dialect="postgresql")
    assert res_col["is_safe"] is False
    assert any("salaire_secret" in e for e in res_col["errors"])

    multi_sql = "SELECT id FROM users LIMIT 1; DELETE FROM users;"
    res_multi = SQLASTGuard.validate(multi_sql, large_schema, dialect="postgresql")
    assert res_multi["is_safe"] is False
    assert any("multi-requêtes" in e.lower() for e in res_multi["errors"])
    print(" -> Validation Test 2 (AST sqlglot) : OK.")

    # ------------------------------------------------------------------
    # Test 3 : Sortie structurée Pydantic + Boucle agentique d'auto-correction
    # ------------------------------------------------------------------
    print("\n[TEST 3] Boucle agentique d'auto-correction (Reflexion) + Structured Output...")
    mock_llm = MockSelfCorrectingLLM()
    gen = TextToSQLGenerator(schema_context=large_schema, llm_client=mock_llm)
    res_agent = gen.generate_sql("Liste les utilisateurs actifs", max_retries=2)
    print(f" -> Statut final : {res_agent['status']}")
    print(f" -> Tentatives : {res_agent['attempts']} (auto-corrigé : {res_agent['self_corrected']})")
    print(f" -> SQL final : {res_agent['generated_sql']}")
    print(f" -> Explication : {res_agent['explanation']} (confiance={res_agent['confidence']})")
    assert res_agent["status"] == "SUCCESS"
    assert res_agent["attempts"] == 2
    assert res_agent["self_corrected"] is True
    assert res_agent["safety_checks"]["ast_validated"] is True
    assert "colonne_imaginaire" not in res_agent["generated_sql"]
    assert res_agent["rag_context"]["embedding_backend"] == "tfidf_cosine"
    print(" -> Validation Test 3 (Reflexion & Structured Output) : OK.")

    print("\n" + "=" * 72)
    print(" TOUS LES TESTS IA GÉNÉRATIVE & NLP VALIDÉS AVEC SUCCÈS (3/3)")
    print("=" * 72 + "\n")


if __name__ == "__main__":
    run_tests()

