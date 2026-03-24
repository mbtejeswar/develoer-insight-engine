"""
Release Validation Service
===========================
Novel Algorithm: Cross-Phase SDLC Knowledge Graph + GNN Release Risk Classifier

Five deterministic audit dimensions (checklist layer):
  1. JIRA Audit        (20%): fixVersion, priority, AC completeness, story points
  2. Document Audit    (20%): BRD attached or Confluence link present
  3. Bitbucket Audit   (25%): PR merged, branch naming, no open comments
  4. Test Evidence     (20%): TestGen comments on ticket, test file attached
  5. LLM Security      (15%): LLM 2-pass scan of PR diff for security smells

GNN layer (SDLCGraphClassifier):
  - Reads complete SDLC Knowledge Graph subgraph for this ticket
  - Runs SDLCGraphClassifier → P(GREEN), P(AMBER), P(RED)
  - Cross-phase message passing uses ALL prior agent outputs as features
  - Final verdict = blend(deterministic=0.6, GNN=0.4) when trained
  - Explainability: attention weights identify which phase caused risk

Research contribution: The GNN classifier uses cross-phase signals
(requirement gaps, BRD clarity, code violations, test coverage)
to predict release readiness — surpassing single-phase checklist approaches.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from config.settings import get_settings
from agent.llm import get_llm
from integrations.bitbucket_client import get_bitbucket_client
from graph.sdlc_knowledge_graph import get_sdlc_knowledge_graph
from services.jira_data_collector import JiraDataCollector
from utils.logger import get_logger

logger = get_logger(__name__)

# ── Audit weights ──────────────────────────────────────────────────────────
AUDIT_WEIGHTS = {
    "jira_audit": 0.20,
    "document_audit": 0.20,
    "bitbucket_audit": 0.25,
    "test_evidence": 0.20,
    "security_review": 0.15,
}

# Blend weights for combining deterministic + GNN scores
DETERMINISTIC_BLEND = 0.60
GNN_BLEND = 0.40
MIN_GNN_SAMPLES = 10  # minimum labelled tickets before GNN is used


class ReleaseValidationService:
    """
    Orchestrates the 5-dimension audit + GNN classifier for ReleaseGuard.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.llm = get_llm()
        self.bitbucket = get_bitbucket_client()
        self.sdlc_graph = get_sdlc_knowledge_graph()
        self.data_collector = JiraDataCollector()
        logger.info("[ReleaseValidation] Initialised")

    def validate(self, issue_key: str) -> Dict[str, Any]:
        """
        Run full release validation for a JIRA ticket.

        Returns:
            {
              verdict: "GREEN" | "AMBER" | "RED",
              final_score: float,
              deterministic_score: float,
              gnn_score: float | None,
              audit_results: {dimension: {score, details, passed}},
              gnn_explanation: {phase: attention_weight},
              recommendations: [...],
            }
        """
        result: Dict[str, Any] = {
            "issue_key": issue_key,
            "verdict": "RED",
            "final_score": 0.0,
            "deterministic_score": 0.0,
            "gnn_score": None,
            "audit_results": {},
            "gnn_explanation": {},
            "recommendations": [],
            "success": False,
        }

        try:
            jira_data = self.data_collector.collect(issue_key)

            # ── 5 Deterministic audit dimensions ──────────────────────────
            audit_results: Dict[str, Dict[str, Any]] = {}

            logger.info(f"[ReleaseValidation] Running JIRA audit for {issue_key}")
            audit_results["jira_audit"] = self._audit_jira(issue_key, jira_data)

            logger.info(f"[ReleaseValidation] Running document audit for {issue_key}")
            audit_results["document_audit"] = self._audit_documents(issue_key, jira_data)

            logger.info(f"[ReleaseValidation] Running Bitbucket audit for {issue_key}")
            audit_results["bitbucket_audit"] = self._audit_bitbucket(issue_key)

            logger.info(f"[ReleaseValidation] Running test evidence audit for {issue_key}")
            audit_results["test_evidence"] = self._audit_test_evidence(issue_key, jira_data)

            logger.info(f"[ReleaseValidation] Running LLM security review for {issue_key}")
            audit_results["security_review"] = self._audit_security_llm(issue_key)

            result["audit_results"] = audit_results

            # ── Weighted deterministic score ───────────────────────────────
            deterministic_score = sum(
                AUDIT_WEIGHTS[dim] * audit["score"]
                for dim, audit in audit_results.items()
                if dim in AUDIT_WEIGHTS
            )
            result["deterministic_score"] = round(deterministic_score, 4)

            # ── GNN classifier ─────────────────────────────────────────────
            gnn_result = self._run_gnn_classifier(issue_key)
            gnn_score = gnn_result.get("risk_score")  # lower = better (GREEN)
            gnn_verdict_probs = gnn_result.get("probabilities", {})
            gnn_attention = gnn_result.get("attention_explanation", {})

            if gnn_score is not None:
                # Convert GNN "green probability" to a quality score
                gnn_quality = gnn_verdict_probs.get("GREEN", 0.5)
                result["gnn_score"] = round(gnn_quality, 4)
                result["gnn_explanation"] = gnn_attention

                # Blend
                final_score = (
                    DETERMINISTIC_BLEND * deterministic_score
                    + GNN_BLEND * gnn_quality
                )
            else:
                final_score = deterministic_score
                result["gnn_score"] = None

            result["final_score"] = round(final_score, 4)

            # ── Verdict ────────────────────────────────────────────────────
            if final_score >= self.settings.release_guard_green_threshold:
                verdict = "GREEN"
            elif final_score >= self.settings.release_guard_amber_threshold:
                verdict = "AMBER"
            else:
                verdict = "RED"
            result["verdict"] = verdict

            # ── Recommendations ────────────────────────────────────────────
            result["recommendations"] = self._build_recommendations(
                audit_results, gnn_attention
            )

            result["success"] = True
            logger.info(
                f"[ReleaseValidation] {issue_key}: {verdict} "
                f"(det={deterministic_score:.3f}, "
                f"gnn={result['gnn_score']}, "
                f"final={final_score:.3f})"
            )

        except Exception as exc:
            logger.error(
                f"[ReleaseValidation] Validation failed for {issue_key}: {exc}",
                exc_info=True,
            )
            result["error"] = str(exc)

        return result

    # ── Audit dimensions ───────────────────────────────────────────────────

    def _audit_jira(
        self, issue_key: str, jira_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Check JIRA field completeness (20% weight)."""
        checks = {
            "has_fix_version": bool(jira_data.get("fix_version") or jira_data.get("fixVersions")),
            "has_priority": bool(jira_data.get("priority")),
            "has_acceptance_criteria": bool(
                jira_data.get("acceptance_criteria") or
                (jira_data.get("description") and len(jira_data.get("description", "")) > 50)
            ),
            "has_story_points": bool(
                jira_data.get("story_points") or jira_data.get("customfield_10016")
            ),
            "has_assignee": bool(jira_data.get("assignee")),
        }
        passed = sum(1 for v in checks.values() if v)
        score = passed / len(checks)

        missing = [k.replace("has_", "").replace("_", " ") for k, v in checks.items() if not v]
        return {
            "score": round(score, 3),
            "passed": score >= 0.6,
            "checks": checks,
            "missing": missing,
            "details": f"{passed}/{len(checks)} JIRA fields complete",
        }

    def _audit_documents(
        self, issue_key: str, jira_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Check BRD and documentation presence (20% weight)."""
        checks = {
            "brd_attached": False,
            "confluence_link": False,
        }

        # Check JIRA attachments for BRD
        try:
            issue = get_jira_client_fn().issue(issue_key)
            attachments = issue.fields.attachment or []
            brd_files = [
                a for a in attachments
                if "brd" in (getattr(a, "filename", "") or "").lower()
                or "requirements" in (getattr(a, "filename", "") or "").lower()
            ]
            checks["brd_attached"] = len(brd_files) > 0
        except Exception:
            pass

        # Check description for Confluence link
        desc = jira_data.get("description", "") or ""
        checks["confluence_link"] = "atlassian.net/wiki" in desc or "confluence" in desc.lower()

        # Check SDLC graph for BRD node
        nodes, _ = self.sdlc_graph.get_subgraph_for_ticket(issue_key)
        brd_node = any(n.get("node_type") == "BRD_SECTION" for n in nodes)
        if brd_node:
            checks["brd_attached"] = True  # BRDArchitect ran → BRD exists

        passed = sum(1 for v in checks.values() if v)
        score = passed / len(checks)

        return {
            "score": round(score, 3),
            "passed": score >= 0.5,
            "checks": checks,
            "details": (
                "BRD found in SDLC graph or attached"
                if checks["brd_attached"]
                else "No BRD document detected"
            ),
        }

    def _audit_bitbucket(self, issue_key: str) -> Dict[str, Any]:
        """Check Bitbucket PR status and branch naming (25% weight)."""
        checks = {
            "pr_exists": False,
            "pr_merged": False,
            "branch_naming_valid": False,
            "no_open_comments": False,
        }

        if not self.bitbucket.is_enabled:
            return {
                "score": 0.5,  # neutral when not configured
                "passed": True,
                "checks": checks,
                "details": "Bitbucket not configured — audit skipped",
            }

        pr_info = self.bitbucket.find_pr_for_ticket(issue_key)
        if not pr_info:
            return {
                "score": 0.0,
                "passed": False,
                "checks": checks,
                "details": "No Bitbucket PR found for this ticket",
            }

        checks["pr_exists"] = True
        checks["pr_merged"] = pr_info.get("state") == "MERGED"
        branch_check = self.bitbucket.validate_branch_naming(
            pr_info.get("source_branch", ""), issue_key
        )
        checks["branch_naming_valid"] = branch_check.get("valid", False)
        checks["no_open_comments"] = pr_info.get("comment_count", 0) == 0

        passed_count = sum(1 for v in checks.values() if v)
        score = passed_count / len(checks)

        return {
            "score": round(score, 3),
            "passed": score >= 0.6,
            "checks": checks,
            "pr_id": pr_info.get("id"),
            "pr_state": pr_info.get("state"),
            "branch": pr_info.get("source_branch"),
            "details": (
                f"PR #{pr_info['id']} ({pr_info['state']}), "
                f"branch: {pr_info.get('source_branch', 'N/A')}"
            ),
        }

    def _audit_test_evidence(
        self, issue_key: str, jira_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Check test generation evidence on the ticket (20% weight)."""
        checks = {
            "unit_tests_generated": False,
            "functional_tests_generated": False,
            "test_file_attached": False,
        }

        # Check SDLC graph for TEST_CASE nodes
        nodes, _ = self.sdlc_graph.get_subgraph_for_ticket(issue_key)
        test_nodes = [n for n in nodes if n.get("node_type") == "TEST_CASE"]

        for tn in test_nodes:
            if tn.get("test_type") == "unit":
                checks["unit_tests_generated"] = True
            elif tn.get("test_type") == "functional":
                checks["functional_tests_generated"] = True

        # Check JIRA comments for TestGen markers
        try:
            issue = get_jira_client_fn().issue(issue_key)
            comments = getattr(issue.fields, "comment", None)
            if comments:
                for c in (comments.comments or []):
                    body = getattr(c, "body", "") or ""
                    if "UnitTestGen" in body or "unit test" in body.lower():
                        checks["unit_tests_generated"] = True
                    if "FunctionalTestGen" in body or "bdd scenario" in body.lower():
                        checks["functional_tests_generated"] = True
        except Exception:
            pass

        # Check for test file attachments
        try:
            issue = get_jira_client_fn().issue(issue_key)
            for att in (getattr(issue.fields, "attachment", None) or []):
                fname = getattr(att, "filename", "") or ""
                if fname.startswith("unit_tests_") or fname.endswith(".feature"):
                    checks["test_file_attached"] = True
        except Exception:
            pass

        passed = sum(1 for v in checks.values() if v)
        score = passed / len(checks)

        return {
            "score": round(score, 3),
            "passed": score >= 0.5,
            "checks": checks,
            "test_node_count": len(test_nodes),
            "details": (
                f"{'Unit tests ✓' if checks['unit_tests_generated'] else 'Unit tests ✗'}, "
                f"{'BDD scenarios ✓' if checks['functional_tests_generated'] else 'BDD scenarios ✗'}"
            ),
        }

    def _audit_security_llm(self, issue_key: str) -> Dict[str, Any]:
        """
        LLM 2-pass security review of PR diff (15% weight).

        Pass 1: Detect potential security issues.
        Pass 2: Filter false positives (self-reflection).
        """
        diff_content = ""
        if self.bitbucket.is_enabled:
            pr_info = self.bitbucket.find_pr_for_ticket(issue_key)
            if pr_info:
                diff_content = self.bitbucket.get_pr_diff(pr_info["id"])[:3000]

        if not diff_content:
            return {
                "score": 0.7,  # neutral when no diff available
                "passed": True,
                "issues": [],
                "details": "No PR diff available — security review skipped",
            }

        # Pass 1: detect
        pass1 = self.llm.invoke(
            prompt=f"""Review this code diff for security issues:

```diff
{diff_content}
```

Check for:
1. Hardcoded secrets, passwords, API keys
2. SQL string concatenation (injection risk)
3. eval() or exec() calls
4. Logging of sensitive data (passwords, tokens)
5. Missing input validation
6. Insecure random number generation (use secrets, not random)
7. Path traversal vulnerabilities

List only REAL issues with line numbers. Output: JSON array of issue objects:
[{{"severity": "HIGH|MEDIUM|LOW", "type": "...", "description": "...", "line": N}}]
or [] if no issues found.""",
            system_prompt="You are a security code reviewer. Be precise and avoid false positives.",
            max_tokens=600,
            temperature=0.2,
        )

        # Pass 2: filter false positives
        pass2 = self.llm.invoke(
            prompt=f"""Review this security finding list and remove false positives:

{pass1}

For each issue: Is this a real security risk in production code, or a false positive (e.g. test code, comments, documentation)?
Return only REAL security issues as a JSON array.
If no real issues remain, return [].""",
            system_prompt=(
                "You are filtering security review false positives. "
                "Be conservative — only keep confirmed real issues."
            ),
            max_tokens=400,
            temperature=0.1,
        )

        # Parse issues
        import json, re
        issues = []
        try:
            match = re.search(r"\[.*?\]", pass2, re.DOTALL)
            if match:
                issues = json.loads(match.group())
        except Exception:
            pass

        high_issues = [i for i in issues if i.get("severity") == "HIGH"]
        score = max(0.0, 1.0 - 0.4 * len(high_issues) - 0.1 * len(issues))

        return {
            "score": round(score, 3),
            "passed": len(high_issues) == 0,
            "issues": issues[:5],
            "details": (
                f"{len(issues)} security issues found "
                f"({len(high_issues)} HIGH severity)"
                if issues
                else "No security issues detected"
            ),
        }

    # ── GNN Classifier ─────────────────────────────────────────────────────

    def _run_gnn_classifier(self, issue_key: str) -> Dict[str, Any]:
        """
        Run SDLCGraphClassifier on the ticket's SDLC subgraph.

        Returns:
            {
              predicted_verdict: str,
              probabilities: {GREEN: float, AMBER: float, RED: float},
              risk_score: float,
              attention_explanation: {phase: float},
              trained: bool,
            }
        """
        empty = {
            "predicted_verdict": None,
            "probabilities": {},
            "risk_score": None,
            "attention_explanation": {},
            "trained": False,
        }

        try:
            import torch
            import pathlib
            from graph.gnn_models import SDLCGraphClassifier

            ckpt = pathlib.Path("state/sdlc_knowledge_graph/sdlc_classifier.pt")
            if not ckpt.exists():
                logger.info(
                    "[ReleaseValidation] SDLCGraphClassifier not trained — "
                    "using deterministic score only"
                )
                return empty

            # Check if enough training samples
            training_data = self.sdlc_graph.to_training_dataset(min_phases=3)
            if len(training_data) < MIN_GNN_SAMPLES:
                logger.info(
                    f"[ReleaseValidation] Only {len(training_data)} labelled samples "
                    f"(need {MIN_GNN_SAMPLES}) — GNN not used"
                )
                return empty

            pyg_data = self.sdlc_graph.to_pyg_data_for_ticket(issue_key)
            if pyg_data is None:
                return empty

            model = SDLCGraphClassifier(in_channels=8)
            model.load_state_dict(torch.load(str(ckpt), map_location="cpu"))

            gnn_result = model.predict(pyg_data.x, pyg_data.edge_index)
            gnn_result["trained"] = True

            # Build attention explanation (map to phase names)
            attn_weights = gnn_result.get("attention_weights", [])
            nodes, _ = self.sdlc_graph.get_subgraph_for_ticket(issue_key)
            phase_attn: Dict[str, float] = {}
            for i, node in enumerate(nodes):
                if i < len(attn_weights):
                    nt = node.get("node_type", "UNKNOWN")
                    phase_attn[nt] = max(phase_attn.get(nt, 0.0), attn_weights[i])
            gnn_result["attention_explanation"] = phase_attn

            logger.info(
                f"[ReleaseValidation] GNN verdict for {issue_key}: "
                f"{gnn_result['predicted_verdict']} "
                f"(P_GREEN={gnn_result['probabilities'].get('GREEN', 0):.3f})"
            )
            return gnn_result

        except Exception as exc:
            logger.debug(f"[ReleaseValidation] GNN inference error: {exc}")
            return empty

    # ── Recommendations ────────────────────────────────────────────────────

    def _build_recommendations(
        self,
        audit_results: Dict[str, Dict[str, Any]],
        gnn_attention: Dict[str, float],
    ) -> List[str]:
        recs: List[str] = []

        for dim, audit in audit_results.items():
            if audit.get("passed"):
                continue
            if dim == "jira_audit":
                missing = audit.get("missing", [])
                if missing:
                    recs.append(
                        f"Complete JIRA fields: {', '.join(missing)}"
                    )
            elif dim == "document_audit":
                recs.append(
                    "Attach BRD document or add Confluence link to ticket description"
                )
            elif dim == "bitbucket_audit":
                pr_state = audit.get("pr_state")
                if pr_state and pr_state != "MERGED":
                    recs.append("Merge the Bitbucket PR before release")
                if not audit.get("checks", {}).get("branch_naming_valid"):
                    recs.append(
                        f"Rename branch to follow convention: "
                        f"feature/{'{issue_key}'.lower()}-description"
                    )
            elif dim == "test_evidence":
                if not audit.get("checks", {}).get("unit_tests_generated"):
                    recs.append(
                        "Run UnitTestGen: POST /test-gen/unit to generate missing unit tests"
                    )
                if not audit.get("checks", {}).get("functional_tests_generated"):
                    recs.append(
                        "Run FunctionalTestGen: POST /test-gen/functional for BDD scenarios"
                    )
            elif dim == "security_review":
                issues = audit.get("issues", [])
                if issues:
                    recs.append(
                        f"Resolve {len(issues)} security issue(s): "
                        + "; ".join(
                            i.get("description", "")[:60] for i in issues[:2]
                        )
                    )

        # GNN-based recommendation
        if gnn_attention:
            riskiest_phase = max(gnn_attention, key=gnn_attention.get)
            attn_val = gnn_attention[riskiest_phase]
            if attn_val > 0.5:
                recs.append(
                    f"GNN attention highlights {riskiest_phase} as the "
                    f"highest-risk phase (attention={attn_val:.2f}) — "
                    "review this phase carefully"
                )

        return recs[:8]


def get_jira_client_fn():
    from jira_integration.client import get_jira_client
    return get_jira_client()


# ── Singleton ──────────────────────────────────────────────────────────────
_release_validation_service: Optional[ReleaseValidationService] = None


def get_release_validation_service() -> ReleaseValidationService:
    global _release_validation_service
    if _release_validation_service is None:
        _release_validation_service = ReleaseValidationService()
    return _release_validation_service
