"""
Code Review Service — AST-GNN Code Review Orchestration
=========================================================
Novel Algorithm: Three-Tier Code Review

Tier 1 (Algorithmic):  CodeEntityGNN scores each node in the Code Entity
                        Graph built from AST analysis — detects naming
                        violations and documentation gaps without any LLM call.

Tier 2 (RAG-grounded): BRDHistorian.get_naming_patterns() retrieves
                        historically approved conventions from past BRDs,
                        grounding the review in organisational memory.

Tier 3 (LLM with Self-Reflection):
                        Pass 1 — generate review using GNN scores + RAG context.
                        Pass 2 — self-reflect: filter false positives, add
                                 explanations, rank by severity.

Research contribution: Combining AST-GNN structural analysis with RAG
retrieval and LLM self-reflection achieves higher review precision than
any single-tier approach.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from config.settings import get_settings
from agent.llm import get_llm
from integrations.bitbucket_client import get_bitbucket_client
from graph.ast_graph_builder import get_ast_graph_builder, CodeEntityGraph
from retrieval.brd_historian import get_brd_historian
from retrieval.rara_engine import get_rara_engine
from services.jira_data_collector import JiraDataCollector
from utils.logger import get_logger

logger = get_logger(__name__)

# ── Severity thresholds ────────────────────────────────────────────────────
GNN_VIOLATION_THRESHOLD = 0.55   # per-node score above this = violation flag
HIGH_VIOLATION_RATIO = 0.3       # >30% nodes flagged → FAIL
MEDIUM_VIOLATION_RATIO = 0.1     # 10–30% → WARN
PASS_VERDICT = "PASS"
WARN_VERDICT = "WARN"
FAIL_VERDICT = "FAIL"


class CodeReviewService:
    """
    Orchestrates the AST-GNN code review pipeline for CodeGuard.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.llm = get_llm()
        self.bitbucket = get_bitbucket_client()
        self.ast_builder = get_ast_graph_builder()
        self.historian = get_brd_historian()
        self.rara = get_rara_engine()
        self.data_collector = JiraDataCollector()
        logger.info("[CodeReview] CodeReviewService initialised")

    def review(self, issue_key: str) -> Dict[str, Any]:
        """
        Run the three-tier AST-GNN code review for a JIRA ticket.

        Returns:
            {
              verdict: "PASS" | "WARN" | "FAIL",
              issues: [list of issue dicts],
              recommendations: [list of str],
              gnn_scores: {entity_name: score},
              violation_ratio: float,
              naming_patterns: [...],
              pr_details: {...},
              llm_review: str,
              execution_ms: int,
            }
        """
        start_ms = int(datetime.now().timestamp() * 1000)
        result: Dict[str, Any] = {
            "issue_key": issue_key,
            "verdict": PASS_VERDICT,
            "issues": [],
            "recommendations": [],
            "gnn_scores": {},
            "violation_ratio": 0.0,
            "naming_patterns": [],
            "pr_details": None,
            "llm_review": "",
            "execution_ms": 0,
            "success": False,
        }

        try:
            # Step 1: Collect JIRA ticket data
            logger.info(f"[CodeReview] Step 1: Collecting JIRA data for {issue_key}")
            jira_data = self.data_collector.collect(issue_key)
            issue_summary = jira_data.get("summary", issue_key)
            ac_text = jira_data.get("acceptance_criteria", "") or jira_data.get("description", "")

            # Step 2: Find Bitbucket PR
            logger.info(f"[CodeReview] Step 2: Searching Bitbucket PR for {issue_key}")
            pr_info = None
            file_contents: Dict[str, str] = {}

            if self.bitbucket.is_enabled:
                pr_info = self.bitbucket.find_pr_for_ticket(issue_key)
                if pr_info:
                    result["pr_details"] = pr_info
                    file_contents = self.bitbucket.get_pr_file_contents(
                        pr_info["id"], max_files=8, max_chars_per_file=3000
                    )
                    logger.info(
                        f"[CodeReview] Found PR #{pr_info['id']} with "
                        f"{len(file_contents)} source files"
                    )
                else:
                    logger.info(
                        f"[CodeReview] No PR found for {issue_key} — "
                        "running review on ticket context only"
                    )

            # Step 3: Build Code Entity Graph from AST
            logger.info(f"[CodeReview] Step 3: Building Code Entity Graph (AST-GNN)")
            ceg: CodeEntityGraph = self.ast_builder.build(file_contents)
            ceg_summary = ceg.get_summary()
            language = (ceg_summary.get("languages") or ["python"])[0]

            # Step 4: Tier 1 — GNN anomaly scoring
            logger.info(f"[CodeReview] Step 4: Tier 1 — GNN anomaly scoring")
            gnn_scores, violation_nodes = self._run_gnn_scoring(ceg)
            result["gnn_scores"] = gnn_scores
            violation_ratio = len(violation_nodes) / max(ceg.node_count(), 1)
            result["violation_ratio"] = round(violation_ratio, 3)

            # Step 5: Tier 2 — RAG naming patterns from Historian
            logger.info(f"[CodeReview] Step 5: Tier 2 — retrieving naming patterns")
            naming_patterns = self.historian.get_naming_patterns(
                code_context=issue_summary, language=language
            )
            result["naming_patterns"] = naming_patterns

            # Step 6: Tier 2b — RARA similar tickets for code context
            rara_context = ""
            try:
                ticket_text = f"{issue_summary} {ac_text[:300]}"
                evidence = self.rara.retrieve(ticket_text, top_k=3)
                rara_context = self._format_rara_context(evidence)
            except Exception as exc:
                logger.debug(f"[CodeReview] RARA retrieval skipped: {exc}")

            # Step 7: Tier 3 — LLM review with self-reflection
            logger.info(f"[CodeReview] Step 7: Tier 3 — LLM self-reflection review")
            llm_review = self._llm_review_with_reflection(
                issue_key=issue_key,
                issue_summary=issue_summary,
                ac_text=ac_text,
                file_contents=file_contents,
                ceg_summary=ceg_summary,
                violation_nodes=violation_nodes,
                naming_patterns=naming_patterns,
                rara_context=rara_context,
                pr_info=pr_info,
            )
            result["llm_review"] = llm_review

            # Step 8: Parse structured issues from LLM output
            issues, recommendations = self._parse_review_output(
                llm_review, violation_nodes, ceg
            )
            result["issues"] = issues
            result["recommendations"] = recommendations

            # Step 9: Determine final verdict
            verdict = self._determine_verdict(violation_ratio, issues)
            result["verdict"] = verdict

            result["success"] = True

        except Exception as exc:
            logger.error(f"[CodeReview] Review failed for {issue_key}: {exc}", exc_info=True)
            result["error"] = str(exc)

        result["execution_ms"] = int(datetime.now().timestamp() * 1000) - start_ms
        logger.info(
            f"[CodeReview] {issue_key}: {result['verdict']} "
            f"(violation_ratio={result['violation_ratio']:.2f}, "
            f"{len(result['issues'])} issues, {result['execution_ms']}ms)"
        )
        return result

    # ── Tier 1: GNN Scoring ────────────────────────────────────────────────

    def _run_gnn_scoring(
        self, ceg: CodeEntityGraph
    ) -> Tuple[Dict[str, float], List[Dict[str, Any]]]:
        """
        Run CodeEntityGNN (or heuristic fallback) on the CEG.

        Returns:
            (gnn_scores dict, violation_nodes list)
        """
        if ceg.is_empty():
            return {}, []

        import numpy as np

        feature_matrix = ceg.to_feature_matrix()

        # Attempt GNN inference
        scores_np = None
        try:
            import torch
            from graph.gnn_models import CodeEntityGNN

            pyg_data = ceg.to_pyg_data()
            if pyg_data is not None:
                model = CodeEntityGNN(in_channels=6)
                # Try to load trained checkpoint
                import pathlib
                ckpt = pathlib.Path("state/code_entity_gnn.pt")
                if ckpt.exists():
                    model.load_state_dict(
                        torch.load(str(ckpt), map_location="cpu")
                    )
                    scores_tensor = model.score_nodes(pyg_data.x, pyg_data.edge_index)
                    scores_np = scores_tensor.numpy()
                    logger.debug("[CodeReview] Used trained CodeEntityGNN")
                else:
                    # Heuristic mode
                    scores_tensor = CodeEntityGNN.heuristic_score(feature_matrix)
                    scores_np = scores_tensor.numpy()
                    logger.debug("[CodeReview] Used heuristic GNN scoring")
        except Exception as exc:
            logger.debug(f"[CodeReview] GNN scoring error, using heuristic: {exc}")
            import numpy as np_inner
            # Pure numpy heuristic fallback
            naming_scores = feature_matrix[:, 3]
            has_doc = feature_matrix[:, 1]
            complexity = feature_matrix[:, 2]
            is_public = feature_matrix[:, 4]
            naming_violation = (naming_scores < 0.5).astype(float)
            doc_violation = (
                (is_public > 0.5) & (has_doc < 0.5) & (complexity > 0.25)
            ).astype(float)
            scores_np = np_inner.clip(naming_violation + doc_violation, 0, 1)

        if scores_np is None:
            return {}, []

        gnn_scores: Dict[str, float] = {}
        violation_nodes: List[Dict[str, Any]] = []

        for i, node in enumerate(ceg.nodes):
            score = float(scores_np[i]) if i < len(scores_np) else 0.0
            name = node.get("short_name", node.get("name", f"node_{i}"))
            gnn_scores[name] = round(score, 3)

            if score >= GNN_VIOLATION_THRESHOLD:
                reasons = []
                features = feature_matrix[i] if i < len(feature_matrix) else [0] * 6
                if features[3] < 0.5:
                    reasons.append(
                        f"naming convention violation (score={features[3]:.2f})"
                    )
                if features[4] > 0.5 and features[1] < 0.5:
                    reasons.append("public entity missing docstring")
                if features[2] > 0.5:
                    reasons.append(f"high complexity (normalised={features[2]:.2f})")

                violation_nodes.append(
                    {
                        "entity": name,
                        "type": node.get("type", "function"),
                        "file": node.get("file", "unknown"),
                        "line": node.get("line", 0),
                        "gnn_score": round(score, 3),
                        "reasons": reasons,
                    }
                )

        logger.info(
            f"[CodeReview] GNN: {len(violation_nodes)}/{len(ceg.nodes)} "
            "violations detected"
        )
        return gnn_scores, violation_nodes

    # ── Tier 3: LLM Self-Reflection ────────────────────────────────────────

    def _llm_review_with_reflection(
        self,
        issue_key: str,
        issue_summary: str,
        ac_text: str,
        file_contents: Dict[str, str],
        ceg_summary: Dict[str, Any],
        violation_nodes: List[Dict[str, Any]],
        naming_patterns: List[Dict[str, Any]],
        rara_context: str,
        pr_info: Optional[Dict[str, Any]],
    ) -> str:
        """Two-pass LLM review with self-reflection."""

        # Build code snippet (truncated for context)
        code_snippet = ""
        for path, content in list(file_contents.items())[:3]:
            code_snippet += f"\n--- {path} ---\n{content[:800]}\n"

        _total_entities = max(ceg_summary.get("total_entities") or 1, 1)
        _ratio = f"{len(violation_nodes) / _total_entities:.1%}"
        gnn_summary = (
            f"{len(violation_nodes)} entity violations detected (ratio: {_ratio})"
            if ceg_summary.get("total_entities")
            else "No code entities parsed"
        )
        gnn_detail = "\n".join(
            f"- {v['entity']} ({v['type']}, line {v['line']}): {', '.join(v['reasons'])}"
            for v in violation_nodes[:10]
        ) or "(no violations flagged by GNN)"

        naming_context = "\n".join(
            f"- {p.get('pattern_name')}: {p.get('description')} "
            f"(e.g. {', '.join(p.get('examples', [])[:2])})"
            for p in naming_patterns[:4]
        ) or "(no naming patterns retrieved)"

        pr_context = ""
        if pr_info:
            branch_check = self.bitbucket.validate_branch_naming(
                pr_info.get("source_branch", ""), issue_key
            )
            pr_context = (
                f"PR #{pr_info['id']}: {pr_info['title']}\n"
                f"Branch: {pr_info['source_branch']} "
                f"({'valid' if branch_check['valid'] else 'INVALID — ' + branch_check['suggestion']})\n"
                f"State: {pr_info['state']}\n"
                f"Open comments: {pr_info.get('comment_count', 0)}"
            )

        # Pass 1: Generate initial review
        pass1_prompt = f"""You are CodeGuard, an automated code reviewer for JIRA ticket {issue_key}.

**Ticket**: {issue_summary}
**Acceptance Criteria**:
{ac_text[:600] or "(not provided)"}

**GNN Analysis Summary**: {gnn_summary}
**GNN Flagged Entities**:
{gnn_detail}

**Organisational Naming Conventions** (from Historian):
{naming_context}

**Code Samples**:
{code_snippet or "(no code available — reviewing from ticket context)"}

**PR Info**:
{pr_context or "(no PR found)"}

**Historical Context** (similar tickets):
{rara_context[:500] or "(none)"}

Review the code for:
1. Naming convention violations (compare against Organisational Conventions above)
2. Missing docstrings / documentation on public entities
3. Cyclomatic complexity issues
4. AC alignment — does the code appear to implement all acceptance criteria?
5. Security smells (hardcoded secrets, SQL string concatenation, eval(), etc.)

Output a structured review with:
- VERDICT: PASS / WARN / FAIL
- ISSUES: bullet list of specific issues with file + line where possible
- RECOMMENDATIONS: actionable suggestions"""

        pass1_response = self.llm.invoke(
            prompt=pass1_prompt,
            system_prompt=(
                "You are a senior software engineer performing automated code review. "
                "Be specific, reference line numbers and entity names. "
                "Only flag real issues, not style preferences."
            ),
            max_tokens=1200,
            temperature=0.3,
        )

        # Pass 2: Self-reflection — filter false positives
        pass2_prompt = f"""You generated this code review for {issue_key}:

---
{pass1_response}
---

Self-reflection task:
1. Remove any issues that are false positives or style preferences (not real defects)
2. Ensure every ISSUE has a specific entity name or line number (remove vague claims)
3. Rank issues by severity: BLOCKER > MAJOR > MINOR
4. Add a one-line SUMMARY at the top

Output the refined review keeping the same VERDICT / ISSUES / RECOMMENDATIONS structure.
Start your output with: FINAL REVIEW:"""

        final_review = self.llm.invoke(
            prompt=pass2_prompt,
            system_prompt=(
                "You are performing self-reflection on a code review. "
                "Be objective and remove any false positives."
            ),
            max_tokens=1000,
            temperature=0.2,
        )

        return final_review

    # ── Verdict and parsing ────────────────────────────────────────────────

    def _determine_verdict(
        self, violation_ratio: float, issues: List[Dict[str, Any]]
    ) -> str:
        blockers = [i for i in issues if i.get("severity") == "BLOCKER"]
        majors = [i for i in issues if i.get("severity") == "MAJOR"]

        if blockers or violation_ratio > HIGH_VIOLATION_RATIO:
            return FAIL_VERDICT
        if majors or violation_ratio > MEDIUM_VIOLATION_RATIO:
            return WARN_VERDICT
        return PASS_VERDICT

    def _parse_review_output(
        self,
        llm_review: str,
        violation_nodes: List[Dict[str, Any]],
        ceg: CodeEntityGraph,
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Parse structured issues and recommendations from LLM output."""
        issues: List[Dict[str, Any]] = []
        recommendations: List[str] = []

        # Include GNN violations as structured issues
        for vn in violation_nodes:
            issues.append(
                {
                    "entity": vn["entity"],
                    "file": vn["file"],
                    "line": vn["line"],
                    "severity": "MAJOR" if vn["gnn_score"] > 0.75 else "MINOR",
                    "description": "; ".join(vn["reasons"]),
                    "source": "GNN",
                }
            )

        # Parse LLM output for additional issues
        lines = llm_review.splitlines()
        current_section = None
        for line in lines:
            line = line.strip()
            if "BLOCKER" in line.upper():
                severity = "BLOCKER"
            elif "MAJOR" in line.upper() or "WARNING" in line.upper():
                severity = "MAJOR"
            else:
                severity = "MINOR"

            if line.startswith("-") or line.startswith("*"):
                clean = re.sub(r"^[-*]\s*", "", line)
                if "RECOMMENDATION" in current_section_upper(current_section):
                    recommendations.append(clean)
                elif "ISSUE" in current_section_upper(current_section) and clean:
                    issues.append(
                        {
                            "entity": "",
                            "file": "",
                            "line": 0,
                            "severity": severity,
                            "description": clean[:200],
                            "source": "LLM",
                        }
                    )
            elif line.upper().startswith("ISSUE") or line.upper().startswith("FINDING"):
                current_section = "ISSUES"
            elif "RECOMMENDATION" in line.upper():
                current_section = "RECOMMENDATIONS"

        return issues, recommendations[:8]

    def _format_rara_context(self, evidence: List[Dict[str, Any]]) -> str:
        return "\n".join(
            f"- [{e.get('issue_key', '?')}] {e.get('summary', e.get('text', ''))[:120]}"
            for e in evidence[:3]
        )


def current_section_upper(s: Optional[str]) -> str:
    return (s or "").upper()


# ── Singleton ──────────────────────────────────────────────────────────────
_code_review_service: Optional[CodeReviewService] = None


def get_code_review_service() -> CodeReviewService:
    global _code_review_service
    if _code_review_service is None:
        _code_review_service = CodeReviewService()
    return _code_review_service
