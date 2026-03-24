"""
FunctionalTestGen — BDD Functional Test Generation Agent (Test Phase)
======================================================================
Triggered by same status as UnitTestGen; runs IN PARALLEL via separate
background tasks.

Novel Algorithm: Scenario Prerequisite DAG + VGAE Regression Risk Ranking
  1. Parse AC → build prerequisite DAG (topological ordering)
  2. RARA retrieves historically similar tickets that had test failures
  3. VGAE-style embedding similarity predicts which scenarios are "at risk"
  4. Topological sort produces prioritised test execution order
  5. LLM generates Given/When/Then BDD — high-risk scenarios first
  6. Traceability matrix: AC-ID → [SC-001, SC-002, ...] with risk scores

Research contribution: Prerequisite DAG ordering prevents dependency
failures; VGAE regression risk ranking focuses QA on highest-risk paths.
"""

from datetime import datetime
from typing import Any, Dict, Optional
import os
import tempfile

from config.settings import get_settings
from jira_integration.client import get_jira_client
from services.test_gen_service import get_test_gen_service
from graph.sdlc_knowledge_graph import get_sdlc_knowledge_graph
from utils.logger import get_logger

logger = get_logger(__name__)


class FunctionalTestGen:
    """
    FunctionalTestGen agent: Scenario DAG + VGAE BDD generation.

    Triggered by: JIRA status → settings.test_gen_trigger_status
    Runs parallel with UnitTestGen.
    Creates a QA subtask with BDD scenarios attached.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.jira_client = get_jira_client()
        self.test_gen_service = get_test_gen_service()
        self.sdlc_graph = get_sdlc_knowledge_graph()
        logger.info(
            f"[FunctionalTestGen] Initialised "
            f"(trigger={self.settings.test_gen_trigger_status}, "
            f"enabled={self.settings.enable_functional_test_gen})"
        )

    def generate(self, issue_key: str) -> Dict[str, Any]:
        """
        Generate BDD functional test scenarios for a JIRA ticket.

        Steps:
        1. Build Scenario Prerequisite DAG from AC
        2. Compute VGAE regression risk per scenario
        3. LLM generates prioritised Given/When/Then BDD
        4. Build traceability matrix
        5. Add TEST_CASE node to SDLC Knowledge Graph
        6. Post BDD scenarios as JIRA comment
        7. Create QA subtask with scenarios attached
        """
        logger.info(f"[FunctionalTestGen] Starting generation for {issue_key}")

        result: Dict[str, Any] = {
            "issue_key": issue_key,
            "success": False,
            "timestamp": None,
            "error": None,
        }

        if not self.settings.enable_functional_test_gen:
            result["error"] = "FunctionalTestGen is disabled in settings"
            return result

        try:
            # Generate functional tests
            gen_result = self.test_gen_service.generate_functional_tests(issue_key)
            result.update(gen_result)

            scenarios = gen_result.get("scenarios", [])
            traceability = gen_result.get("traceability_matrix", {})
            regression_risks = gen_result.get("regression_risks", {})
            ac_complexity = gen_result.get("ac_complexity_score", 0.0)
            test_file_content = gen_result.get("test_file_content", "")

            # Add TEST_CASE node to SDLC graph
            high_risk_count = sum(
                1 for s in scenarios if s.get("risk_level") == "HIGH"
            )
            self.sdlc_graph.add_test_node(
                issue_key=issue_key,
                test_type="functional",
                test_count=len(scenarios),
                coverage_gaps_found=high_risk_count,  # using high-risk as proxy
                confidence_avg=0.75,
                framework="Gherkin/BDD",
            )

            # Post JIRA comment
            comment = self._build_jira_comment(issue_key, gen_result)
            self.jira_client.add_comment(issue_key, comment)

            # Create QA subtask with scenarios
            qa_subtask_key = self._create_qa_subtask(
                issue_key, scenarios, test_file_content, traceability
            )
            result["qa_subtask_key"] = qa_subtask_key

            result["success"] = True
            result["timestamp"] = datetime.now().isoformat()
            logger.info(
                f"[FunctionalTestGen] Complete for {issue_key}: "
                f"{len(scenarios)} scenarios, complexity={ac_complexity:.1f}"
            )

        except Exception as exc:
            logger.error(
                f"[FunctionalTestGen] Failed for {issue_key}: {exc}", exc_info=True
            )
            result["error"] = str(exc)

        return result

    def _build_jira_comment(
        self, issue_key: str, gen_result: Dict[str, Any]
    ) -> str:
        scenarios = gen_result.get("scenarios", [])
        traceability = gen_result.get("traceability_matrix", {})
        regression_risks = gen_result.get("regression_risks", {})
        ac_complexity = gen_result.get("ac_complexity_score", 0.0)
        dag_order = gen_result.get("dag_order", [])
        test_file_content = gen_result.get("test_file_content", "")

        high_risk = [s for s in scenarios if s.get("risk_level") == "HIGH"]

        lines = [
            "h3. 🔬 FunctionalTestGen — BDD Scenarios Generated",
            "",
            "*Algorithm*: Scenario Prerequisite DAG + VGAE Regression Risk Ranking",
            f"* *Total scenarios*: {len(scenarios)}",
            f"* *High-risk scenarios*: {len(high_risk)} "
            f"(flagged by VGAE regression prediction)",
            f"* *AC Complexity Score*: {ac_complexity:.1f}/10",
            f"* *Prerequisite depth*: {len(dag_order)} ordered steps",
            "",
        ]

        # High risk scenarios
        if high_risk:
            lines += [
                "h4. ⚠️ High-Risk Scenarios (prioritise for regression)",
            ]
            for sc in high_risk[:5]:
                tags_str = " ".join(f"`@{t}`" for t in sc.get("tags", []))
                lines.append(
                    f"* *{sc.get('id', '?')}*: {sc.get('name', '')} {tags_str}"
                )
            lines.append("")

        # All scenarios
        if scenarios:
            lines += [
                "h4. All Test Scenarios",
                "||SC ID||Name||AC Ref||Risk||",
            ]
            for sc in scenarios[:15]:
                risk = sc.get("risk_level", "MEDIUM")
                risk_icon = {"HIGH": "🔴", "MEDIUM": "🟡", "LOW": "🟢"}.get(risk, "⚪")
                lines.append(
                    f"|{sc.get('id', '?')}|{sc.get('name', '')}"
                    f"|{sc.get('ac_ref', '')}|{risk_icon} {risk}|"
                )
            lines.append("")

        # Traceability matrix (first few entries)
        if traceability:
            lines += [
                "h4. Traceability Matrix (AC → Test Scenarios)",
                "||AC ID||Acceptance Criterion||Test Scenarios||Regression Risk||",
            ]
            for ac_id, entry in list(traceability.items())[:8]:
                sc_list = ", ".join(entry.get("test_scenarios", [])[:3])
                risk_val = entry.get("risk", 0.0)
                risk_str = f"{risk_val:.2f}"
                lines.append(
                    f"|{ac_id}|{entry.get('ac_text', '')[:60]}|{sc_list}|{risk_str}|"
                )
            lines.append("")

        # BDD preview
        if test_file_content:
            preview = "\n".join(test_file_content.splitlines()[:40])
            lines += [
                "h4. Gherkin BDD Preview (first 40 lines)",
                "{code:gherkin}",
                preview,
                "{code}",
                "",
            ]

        lines += [
            "h4. Next Steps",
            "* Review BDD scenarios — attached to QA subtask",
            "* Run automated BDD tests using Cucumber / SpecFlow",
            "* Mark failing scenarios as @regression for tracking",
            "* Link test results before moving to Pre-Production",
        ]

        return "\n".join(lines)

    def _create_qa_subtask(
        self,
        issue_key: str,
        scenarios: list,
        test_file_content: str,
        traceability: dict,
    ) -> Optional[str]:
        """
        Create a QA subtask in JIRA with BDD scenarios.

        Returns the new subtask key, or None on failure.
        """
        try:
            subtask_summary = f"QA: Functional Tests for {issue_key}"

            # Build subtask description
            scenario_list = "\n".join(
                f"- {sc.get('id', '?')}: {sc.get('name', '')} "
                f"[{sc.get('risk_level', 'MEDIUM')}]"
                for sc in scenarios[:10]
            )
            description = (
                f"*Auto-generated by FunctionalTestGen (Developer Insight Engine)*\n\n"
                f"Parent ticket: {issue_key}\n\n"
                f"*Test Scenarios ({len(scenarios)} total)*:\n{scenario_list}\n\n"
                f"*Traceability*: {len(traceability)} AC entries\n\n"
                f"See full BDD file in attachments."
            )

            # Create subtask
            parent_data = self.jira_client.get_issue(issue_key)
            project_key = parent_data.get("fields", {}).get("project", {}).get("key", self.settings.jira_project_key)

            new_issue = self.jira_client.create_issue(
                fields={
                    "project": {"key": project_key},
                    "summary": subtask_summary,
                    "description": {
                        "type": "doc", "version": 1,
                        "content": [{"type": "paragraph", "content": [{"type": "text", "text": description}]}]
                    },
                    "issuetype": {"name": "Sub-task"},
                    "parent": {"key": issue_key},
                }
            )
            subtask_key = new_issue.key
            logger.info(
                f"[FunctionalTestGen] Created QA subtask {subtask_key}"
            )

            # Attach BDD file to subtask
            if test_file_content and subtask_key:
                self._attach_bdd_file(subtask_key, test_file_content, issue_key)

            return subtask_key

        except Exception as exc:
            logger.warning(
                f"[FunctionalTestGen] QA subtask creation failed: {exc}"
            )
            return None

    def _attach_bdd_file(
        self, subtask_key: str, content: str, issue_key: str
    ) -> None:
        """Attach BDD .feature file to the QA subtask."""
        filename = f"functional_tests_{issue_key.replace('-', '_')}.feature"
        tmp_path = os.path.join(tempfile.gettempdir(), filename)
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                f.write(content)
            import requests
            url = (
                f"{self.jira_client.base_url}"
                f"/rest/api/3/issue/{subtask_key}/attachments"
            )
            with open(tmp_path, "rb") as f:
                resp = requests.post(
                    url,
                    files={"file": (filename, f)},
                    headers={"X-Atlassian-Token": "no-check"},
                    auth=(self.jira_client.email, self.jira_client.api_token),
                    timeout=60,
                )
            if resp.status_code == 200:
                logger.info(
                    f"[FunctionalTestGen] Attached {filename} to {subtask_key}"
                )
        except Exception as exc:
            logger.warning(f"[FunctionalTestGen] BDD file attach error: {exc}")
        finally:
            try:
                os.remove(tmp_path)
            except OSError:
                pass


# ── Singleton ──────────────────────────────────────────────────────────────
_functional_test_gen: Optional[FunctionalTestGen] = None


def get_functional_test_gen() -> FunctionalTestGen:
    global _functional_test_gen
    if _functional_test_gen is None:
        _functional_test_gen = FunctionalTestGen()
    return _functional_test_gen
