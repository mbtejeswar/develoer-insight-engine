"""
UnitTestGen — Unit Test Generation Agent (Test Phase)
======================================================
Triggered when a JIRA ticket transitions to the test_gen_trigger_status.
Runs in PARALLEL with FunctionalTestGen (both are background tasks).

Novel Algorithm: AC-Code Bipartite Graph + VGAE Coverage Gap Prediction
  1. Parse AC into atomic statements
  2. Extract code entities from Bitbucket PR (AST-based)
  3. Build Sentence-BERT bipartite graph: AC nodes ↔ Code Entity nodes
  4. VGAE link prediction identifies code entities with no AC coverage
  5. Generate unit tests for: AC-covered paths AND VGAE-predicted gaps
  6. Confidence score = edge weight × VGAE probability

Research contribution: VGAE gap prediction discovers test coverage needs
beyond direct AC-to-test mapping.
"""

from datetime import datetime
from typing import Any, Dict, Optional
import tempfile
import os

from config.settings import get_settings
from jira_integration.client import get_jira_client
from services.test_gen_service import get_test_gen_service
from graph.sdlc_knowledge_graph import get_sdlc_knowledge_graph
from utils.logger import get_logger

logger = get_logger(__name__)


class UnitTestGen:
    """
    UnitTestGen agent: AC-Code bipartite graph unit test generation.

    Triggered by: JIRA status → settings.test_gen_trigger_status
    Runs parallel with FunctionalTestGen.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.jira_client = get_jira_client()
        self.test_gen_service = get_test_gen_service()
        self.sdlc_graph = get_sdlc_knowledge_graph()
        logger.info(
            f"[UnitTestGen] Initialised "
            f"(trigger={self.settings.test_gen_trigger_status}, "
            f"enabled={self.settings.enable_unit_test_gen})"
        )

    def generate(self, issue_key: str) -> Dict[str, Any]:
        """
        Generate unit tests for a JIRA ticket.

        Steps:
        1. Run AC-Code bipartite graph + VGAE gap prediction
        2. LLM generates framework-appropriate test file
        3. Add TEST_CASE node to SDLC Knowledge Graph
        4. Post test cases as JIRA comment
        5. Attach test file to JIRA ticket
        """
        logger.info(f"[UnitTestGen] Starting generation for {issue_key}")

        result: Dict[str, Any] = {
            "issue_key": issue_key,
            "success": False,
            "timestamp": None,
            "error": None,
        }

        if not self.settings.enable_unit_test_gen:
            result["error"] = "UnitTestGen is disabled in settings"
            return result

        try:
            # Generate tests
            gen_result = self.test_gen_service.generate_unit_tests(issue_key)
            result.update(gen_result)

            test_cases = gen_result.get("test_cases", [])
            framework = gen_result.get("framework", "pytest")
            test_file_content = gen_result.get("test_file_content", "")
            coverage_gaps = gen_result.get("coverage_gaps", [])

            # Add TEST_CASE node to SDLC graph
            gap_count = len(coverage_gaps)
            avg_confidence = (
                sum(gen_result.get("confidence_scores", {}).values())
                / max(len(gen_result.get("confidence_scores", {})), 1)
            )
            self.sdlc_graph.add_test_node(
                issue_key=issue_key,
                test_type="unit",
                test_count=len(test_cases),
                coverage_gaps_found=gap_count,
                confidence_avg=avg_confidence,
                framework=framework,
            )

            # Post JIRA comment
            comment = self._build_jira_comment(issue_key, gen_result)
            self.jira_client.add_comment(issue_key, comment)

            # Attach test file if content generated
            if test_file_content:
                self._attach_test_file(
                    issue_key, test_file_content, framework
                )

            result["success"] = True
            result["timestamp"] = datetime.now().isoformat()
            logger.info(
                f"[UnitTestGen] Complete for {issue_key}: "
                f"{len(test_cases)} tests, {gap_count} VGAE gaps"
            )

        except Exception as exc:
            logger.error(
                f"[UnitTestGen] Failed for {issue_key}: {exc}", exc_info=True
            )
            result["error"] = str(exc)

        return result

    def _build_jira_comment(
        self, issue_key: str, gen_result: Dict[str, Any]
    ) -> str:
        test_cases = gen_result.get("test_cases", [])
        coverage_gaps = gen_result.get("coverage_gaps", [])
        framework = gen_result.get("framework", "pytest")
        summary_text = gen_result.get("summary", "")
        confidence_scores = gen_result.get("confidence_scores", {})
        test_file_content = gen_result.get("test_file_content", "")

        lines = [
            "h3. 🧪 UnitTestGen — Unit Test Cases Generated",
            "",
            f"*Algorithm*: AC-Code Bipartite Graph + VGAE Coverage Gap Prediction",
            f"* *Framework*: {framework}",
            f"* *Tests generated*: {len(test_cases)}",
            f"* *VGAE coverage gaps detected*: {len(coverage_gaps)}",
            f"* *Summary*: {summary_text}",
            "",
        ]

        # Coverage gaps
        if coverage_gaps:
            lines += [
                "h4. VGAE Coverage Gaps (novel test coverage)",
                "*These code entities had no AC coverage — VGAE predicted them as under-tested:*",
                "",
            ]
            for gap in coverage_gaps[:5]:
                prob = gap.get("vgae_probability", 0.5)
                lines.append(
                    f"* `{gap['entity']}` ({gap['type']}): "
                    f"probability={prob:.2f} — {gap['reason']}"
                )
            lines.append("")

        # Test cases table
        if test_cases:
            lines += [
                "h4. Generated Test Cases",
                "||Test ID||Name||AC Reference||Source||Confidence||",
            ]
            for tc in test_cases[:15]:
                tc_id = tc.get("id", "?")
                confidence = confidence_scores.get(tc_id, 0.0)
                source = tc.get("source", "AC")
                source_badge = "⚡ VGAE" if source == "VGAE_GAP" else "✔ AC"
                lines.append(
                    f"|{tc_id}|`{tc.get('name', '')}`"
                    f"|{tc.get('ac_ref', '')}|{source_badge}|{confidence:.2f}|"
                )
            lines.append("")

        # Code snippet (first 30 lines)
        if test_file_content:
            snippet_lines = test_file_content.splitlines()[:30]
            snippet = "\n".join(snippet_lines)
            lines += [
                "h4. Test File Preview (first 30 lines)",
                f"{{code:{framework.lower() if framework == 'pytest' else 'java'}}}",
                snippet,
                "{code}",
                "",
            ]

        lines += [
            "h4. Next Steps",
            "* Review test cases above",
            "* Copy test file to your test directory",
            "* Run tests against the PR branch",
            "* Link test results to this ticket before moving to Pre-Production",
        ]

        return "\n".join(lines)

    def _attach_test_file(
        self, issue_key: str, content: str, framework: str
    ) -> None:
        """Write test content to a temp file and attach to JIRA."""
        ext_map = {
            "pytest": "py", "JUnit": "java", "Jest": "js",
            "NUnit": "cs", "RSpec": "rb", "testing": "go",
        }
        ext = ext_map.get(framework, "txt")
        filename = f"unit_tests_{issue_key.replace('-', '_')}.{ext}"

        tmp_path = os.path.join(tempfile.gettempdir(), filename)
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                f.write(content)

            import requests
            url = f"{self.jira_client.base_url}/rest/api/3/issue/{issue_key}/attachments"
            with open(tmp_path, "rb") as f:
                resp = requests.post(
                    url,
                    files={"file": (filename, f)},
                    headers={"X-Atlassian-Token": "no-check"},
                    auth=(self.jira_client.email, self.jira_client.api_token),
                    timeout=60,
                )
            if resp.status_code == 200:
                logger.info(f"[UnitTestGen] Attached {filename} to {issue_key}")
            else:
                logger.warning(
                    f"[UnitTestGen] Attachment failed: {resp.status_code}"
                )
        except Exception as exc:
            logger.warning(f"[UnitTestGen] File attachment error: {exc}")
        finally:
            try:
                os.remove(tmp_path)
            except OSError:
                pass


# ── Singleton ──────────────────────────────────────────────────────────────
_unit_test_gen: Optional[UnitTestGen] = None


def get_unit_test_gen() -> UnitTestGen:
    global _unit_test_gen
    if _unit_test_gen is None:
        _unit_test_gen = UnitTestGen()
    return _unit_test_gen
