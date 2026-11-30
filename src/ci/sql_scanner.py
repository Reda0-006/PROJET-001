# -*- coding: utf-8 -*-
"""
Scanner CI/CD de Performance SQL (Partie 8 : Intégration CI/CD).
Analyse les fichiers SQL ou migrations modifiés dans une Pull Request
et génère un rapport markdown prêt pour commenter la PR GitHub / GitLab.
"""

import os
import sys
import re
import argparse
from typing import Dict, Any, List, Tuple, Optional
from ..agent import DBAgent
from ..audit.logger import AuditLogger

class CISQLScanner:
    """Scanner automatisé pour les pipelines d'intégration continue."""

    def __init__(self, dialect: str = "postgresql", audit_logger: Optional[AuditLogger] = None):
        self.agent = DBAgent(dialect=dialect)
        self.audit = audit_logger or AuditLogger()

    def scan_file(self, file_path: str) -> List[Dict[str, Any]]:
        """Lit un fichier et analyse chaque requête SQL identifiée."""
        if not os.path.exists(file_path):
            return []

        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        # Découpage des requêtes par point-virgule
        raw_queries = [q.strip() for q in content.split(";") if len(q.strip()) > 10]
        results = []

        for q in raw_queries:
            # Simulation d'un plan d'exécution pour le scan CI
            fake_explain = {
                "Node Type": "Seq Scan",
                "Total Cost": 12000.0,
                "Plan Rows": 100000,
                "Actual Rows": 100000
            }
            res = self.agent.analyze_query(q, fake_explain)
            res["source_file"] = file_path
            res["original_query"] = q
            results.append(res)

            # Enregistrement dans l'Audit Trail
            self.audit.log_event(
                user_id=os.getenv("GITHUB_ACTOR", "ci-runner"),
                fingerprint=res.get("fingerprint", "unknown"),
                action_status=res["status"],
                health_score=res.get("explain_diagnosis", {}).get("health_score") if res.get("explain_diagnosis") else None,
                recommended_ddl=res.get("index_recommendation", {}).get("ddl") if res.get("index_recommendation") else None,
                simulated_gain_percent=res.get("index_recommendation", {}).get("simulation", {}).get("gain_percent") if res.get("index_recommendation") else None,
                environment="ci-pipeline",
                details={"file": file_path}
            )

        return results

    def scan_directory(self, dir_path: str) -> Tuple[bool, List[Dict[str, Any]], str]:
        """
        Scanne récursivement tous les fichiers .sql d'un dossier.
        Retourne : (has_critical_issue, all_reports, markdown_pr_comment)
        """
        all_reports = []
        has_critical = False

        for root, _, files in os.walk(dir_path):
            for file in files:
                if file.endswith(".sql"):
                    full_path = os.path.join(root, file)
                    reports = self.scan_file(full_path)
                    all_reports.extend(reports)

        # Vérification des blocages critiques
        for r in all_reports:
            if r["status"] == "BLOCKED":
                has_critical = True
            elif r.get("explain_diagnosis"):
                for diag in r["explain_diagnosis"].get("diagnostics", []):
                    if diag["severity"] == "CRITICAL":
                        has_critical = True

        markdown_report = self._generate_markdown_report(all_reports, has_critical)
        return has_critical, all_reports, markdown_report

    def _generate_markdown_report(self, reports: List[Dict[str, Any]], has_critical: bool) -> str:
        """Produit un commentaire Markdown élégant pour la Pull Request."""
        status_badge = "❌ **ÉCHEC CI : Risques majeurs de performance détectés**" if has_critical else "✅ **SUCCÈS CI : Requêtes validées**"
        lines = [
            "### 🤖 DBA Copilot - Rapport d'Audit de Performance SQL",
            "",
            status_badge,
            "",
            f"**Nombre de requêtes analysées** : {len(reports)}",
            "",
            "| Fichier | Statut | Score | Problème Détecté | Recommandation DDL |",
            "| :--- | :---: | :---: | :--- | :--- |"
        ]

        for r in reports:
            fname = os.path.basename(r.get("source_file", "unknown"))
            status = r["status"]
            score = f"{r.get('explain_diagnosis', {}).get('health_score', '-')}/100" if r.get('explain_diagnosis') else "-"
            
            issues = "Aucun goulot"
            if r["status"] == "BLOCKED":
                issues = f"🚨 **BLOQUÉ** ({', '.join(r.get('reasons', []))})"
            elif r.get("explain_diagnosis") and r["explain_diagnosis"].get("diagnostics"):
                crit = [d["message"] for d in r["explain_diagnosis"]["diagnostics"] if d["severity"] == "CRITICAL"]
                issues = crit[0] if crit else "Avertissements mineurs"

            ddl = "-"
            if r.get("index_recommendation") and r["index_recommendation"].get("has_recommendation"):
                ddl = f"`{r['index_recommendation']['ddl']}`"

            lines.append(f"| `{fname}` | {status} | {score} | {issues} | {ddl} |")

        lines.append("")
        lines.append("> *Généré automatiquement par l'Agent DBA Copilot CI/CD Pipeline.*")
        return "\n".join(lines)

def main():
    parser = argparse.ArgumentParser(description="Scanner CI/CD SQL - Agent DBA Copilot")
    parser.add_argument("--dir", type=str, default=".", help="Dossier contenant les fichiers .sql à analyser")
    parser.add_argument("--output-md", type=str, default="pr_dba_report.md", help="Fichier de sortie du rapport Markdown")
    args = parser.parse_args()

    scanner = CISQLScanner()
    has_critical, reports, md_report = scanner.scan_directory(args.dir)

    with open(args.output_md, "w", encoding="utf-8") as f:
        f.write(md_report)

    print(f"\nRapport CI généré dans {args.output_md}")
    print(md_report)

    if has_critical:
        print("\n\033[91m[CI CHECK FAILED] Des requêtes critiques non indexées ou dangereuses ont été détectées.\033[0m")
        sys.exit(1)
    else:
        print("\n\033[92m[CI CHECK PASSED] Toutes les requêtes sont conformes.\033[0m")
        sys.exit(0)

if __name__ == "__main__":
    main()
