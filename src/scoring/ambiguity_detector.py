"""
Ambiguity Detector - Multi-layer ambiguity detection in BRD content
Implements Layer 1 (regex) and Layer 3 (LLM) detection
"""

from typing import Dict, Any, List, Tuple
from agent.llm import get_llm
from utils.logger import get_logger
import re


logger = get_logger(__name__)


class AmbiguityDetector:
    """
    Multi-layer ambiguity detection.

    Layers:
    - Layer 1: Regex-based pattern matching (fast, deterministic)
    - Layer 2: NLP-based (SpanBERT + spaCy) - Future Phase 5
    - Layer 3: LLM-based deep analysis (slow, comprehensive)
    - Layer 4: Automated repair - Future Phase 5
    """

    # Layer 1: Ambiguity patterns (regex)
    AMBIGUOUS_PATTERNS = {
        "placeholders": {
            "pattern": r"\b(TBD|TO BE DETERMINED|TO BE DEFINED|TBC|TO BE CONFIRMED|PENDING|FORTHCOMING)\b",
            "severity": "high",
            "description": "Placeholder text indicates incomplete specification",
            "fix": "Replace with specific values or requirements",
        },
        "vague_quantifiers": {
            "pattern": r"\b(appropriate|suitable|relevant|reasonable|adequate|sufficient)\s+(requirements|criteria|measures|standards|performance)\b",
            "severity": "medium",
            "description": "Vague quantifiers without specific metrics",
            "fix": "Replace with quantifiable metrics (e.g., 'response time < 200ms')",
        },
        "etc_references": {
            "pattern": r"\b(etc\.?|et cetera|and so on|and so forth|including but not limited to)\b",
            "severity": "medium",
            "description": "Open-ended references create scope ambiguity",
            "fix": "List all items explicitly or define clear inclusion criteria",
        },
        "conditional_language": {
            "pattern": r"\b(as needed|if necessary|where appropriate|as required|when needed)\b(?!\s+.*\b(measure|metric|criteria)\b)",
            "severity": "low",
            "description": "Conditional language without clear trigger conditions",
            "fix": "Define specific conditions that trigger the requirement",
        },
        "subjective_performance": {
            "pattern": r"\b(fast|quickly|rapidly|efficiently|responsive|scalable|performant)\b(?!\s+(than|compared to|within|under|below))",
            "severity": "medium",
            "description": "Subjective performance claims without metrics",
            "fix": "Add quantifiable performance targets (e.g., 'response time < 200ms')",
        },
        "subjective_usability": {
            "pattern": r"\b(user-friendly|intuitive|easy to use|easy to learn|seamless|smooth)\b",
            "severity": "medium",
            "description": "Subjective usability claims without measurable criteria",
            "fix": "Add measurable UX metrics (e.g., 'task completion rate > 95%')",
        },
        "uncertain_requirements": {
            "pattern": r"\b(might|could|should|may|perhaps|possibly|potentially)\s+\w+\s+(require|feature|function|need)\b",
            "severity": "high",
            "description": "Uncertain language creates implementation ambiguity",
            "fix": "Use definite language (must/shall) or remove the requirement",
        },
        "undefined_terms": {
            "pattern": r"\b(the system|the application|the platform|the module|the component)\b(?!\s+(shall|must|required))",
            "severity": "low",
            "description": "Undefined system references",
            "fix": "Use specific component names or define the scope",
        },
    }

    def __init__(self):
        self.llm = get_llm()
        logger.info("AmbiguityDetector initialized")

    def detect_ambiguities(
        self,
        content: str,
        use_layer1: bool = True,
        use_layer3: bool = True,
    ) -> Dict[str, Any]:
        """
        Detect ambiguities using specified layers.

        Args:
            content: BRD content to analyze
            use_layer1: Enable regex-based detection (default: True)
            use_layer3: Enable LLM-based detection (default: True)

        Returns:
            Dict with:
            - total_count: Total number of ambiguities found
            - layer1_results: List of Layer 1 ambiguities (if enabled)
            - layer3_results: List of Layer 3 ambiguities (if enabled)
            - severity_breakdown: Count by severity (high/medium/low)
            - suggestions: Actionable improvement suggestions
        """
        logger.info("[AmbiguityDetector] Starting multi-layer analysis")

        results = {
            "total_count": 0,
            "layer1_results": [],
            "layer3_results": [],
            "severity_breakdown": {"high": 0, "medium": 0, "low": 0},
            "suggestions": [],
        }

        # Layer 1: Regex-based detection
        if use_layer1:
            layer1_results = self._layer1_detect(content)
            results["layer1_results"] = layer1_results
            for result in layer1_results:
                severity = result["severity"]
                results["severity_breakdown"][severity] += 1

        # Layer 3: LLM-based detection
        if use_layer3:
            layer3_results = self._layer3_detect(content)
            results["layer3_results"] = layer3_results
            for result in layer3_results:
                severity = result.get("severity", "medium")
                results["severity_breakdown"][severity] += 1

        # Calculate total
        results["total_count"] = len(results["layer1_results"]) + len(results["layer3_results"])

        # Generate suggestions
        results["suggestions"] = self._generate_suggestions(results)

        logger.info(
            f"[AmbiguityDetector] Analysis complete - "
            f"Found {results['total_count']} ambiguities "
            f"(Layer 1: {len(results['layer1_results'])}, "
            f"Layer 3: {len(results['layer3_results'])})"
        )

        return results

    def _layer1_detect(self, content: str) -> List[Dict[str, Any]]:
        """
        Layer 1: Regex-based pattern detection.

        Returns:
            List of ambiguity findings with metadata
        """
        findings = []

        for category, config in self.AMBIGUOUS_PATTERNS.items():
            pattern = config["pattern"]
            severity = config["severity"]
            description = config["description"]
            fix = config["fix"]

            matches = re.finditer(pattern, content, re.IGNORECASE)

            for match in matches:
                # Extract context (surrounding text)
                start = max(0, match.start() - 50)
                end = min(len(content), match.end() + 50)
                context = content[start:end].strip()

                findings.append({
                    "category": category,
                    "match": match.group(),
                    "severity": severity,
                    "description": description,
                    "fix": fix,
                    "context": context,
                    "position": match.start(),
                    "layer": 1,
                })

        logger.info(f"[AmbiguityDetector] Layer 1 found {len(findings)} ambiguities")
        return findings

    def _layer3_detect(self, content: str) -> List[Dict[str, Any]]:
        """
        Layer 3: LLM-based deep ambiguity detection.

        Returns:
            List of ambiguity findings with metadata
        """
        findings = []

        # Truncate content for LLM (first 3000 chars)
        content_snippet = content[:3000]

        prompt = f"""Analyze this Business Requirements Document for subtle ambiguity issues that regex patterns might miss.

**BRD Content**:
{content_snippet}

**Your Task**:
Identify ambiguities that indicate unclear, vague, or incomplete requirements.

**Focus Areas**:
1. Requirements with multiple valid interpretations
2. Missing boundary conditions (when does X apply vs not apply?)
3. Undefined dependencies or prerequisites
4. Conflicting or contradictory statements
5. Implicit assumptions not stated explicitly
6. Ambiguous scope boundaries

**Output Format**:
Return a JSON array of findings:
[
    {{
        "quote": "exact text from BRD (max 100 chars)",
        "category": "type of ambiguity (e.g., 'multiple_interpretations', 'missing_boundaries')",
        "description": "why this is ambiguous",
        "severity": "high|medium|low",
        "fix": "specific recommendation to resolve ambiguity"
    }}
]

If no ambiguities found, return an empty array: []"""

        try:
            response = self.llm.invoke(
                prompt=prompt,
                system_prompt="You are an expert business analyst specializing in requirement clarity and ambiguity detection.",
                max_tokens=1500,
                temperature=0.3,
            )

            # Parse LLM response
            import json
            try:
                llm_findings = json.loads(response)

                for finding in llm_findings:
                    findings.append({
                        "category": finding.get("category", "llm_detected"),
                        "match": finding.get("quote", "")[:100],
                        "severity": finding.get("severity", "medium"),
                        "description": finding.get("description", ""),
                        "fix": finding.get("fix", ""),
                        "context": finding.get("quote", "")[:200],
                        "position": -1,  # LLM doesn't provide position
                        "layer": 3,
                    })

            except json.JSONDecodeError as e:
                logger.warning(f"[AmbiguityDetector] Failed to parse LLM response as JSON: {e}")
                # Fallback: try to extract individual lines
                lines = response.split("\n")
                for line in lines:
                    line = line.strip()
                    if line and not line.startswith("[") and not line.startswith("{"):
                        findings.append({
                            "category": "llm_detected",
                            "match": line[:100],
                            "severity": "medium",
                            "description": "LLM-detected ambiguity",
                            "fix": "Review and clarify requirement",
                            "context": line[:200],
                            "position": -1,
                            "layer": 3,
                        })

        except Exception as exc:
            logger.warning(f"[AmbiguityDetector] Layer 3 LLM analysis failed: {exc}")

        logger.info(f"[AmbiguityDetector] Layer 3 found {len(findings)} ambiguities")
        return findings

    def _generate_suggestions(self, results: Dict[str, Any]) -> List[str]:
        """Generate actionable suggestions based on findings"""
        suggestions = []

        # Analyze by severity
        high_severity = results["severity_breakdown"]["high"]
        medium_severity = results["severity_breakdown"]["medium"]
        low_severity = results["severity_breakdown"]["low"]

        if high_severity > 0:
            suggestions.append(
                f"Critical: {high_severity} high-severity ambiguity issues found. "
                "Review and resolve before development starts."
            )

        if medium_severity > 0:
            suggestions.append(
                f"Moderate: {medium_severity} medium-severity issues found. "
                "Clarify these requirements to avoid implementation delays."
            )

        # Category-specific suggestions
        layer1_categories = set(r["category"] for r in results["layer1_results"])

        if "placeholders" in layer1_categories:
            suggestions.append(
                "Replace all TBD/placeholder text with specific requirements or mark as BA-TO-FILL"
            )

        if "vague_quantifiers" in layer1_categories:
            suggestions.append(
                "Add quantitative metrics for all performance and quality requirements"
            )

        if "subjective_performance" in layer1_categories:
            suggestions.append(
                "Define performance targets with specific numbers (e.g., 'response time < 200ms')"
            )

        if "subjective_usability" in layer1_categories:
            suggestions.append(
                "Add measurable UX criteria (e.g., 'task completion rate > 95%', 'SUS score > 70')"
            )

        if "uncertain_requirements" in layer1_categories:
            suggestions.append(
                "Use definite language (must/shall) for required features, remove uncertain features"
            )

        return suggestions

    def get_ambiguity_summary(self, results: Dict[str, Any]) -> str:
        """
        Generate human-readable summary of ambiguity findings.

        Returns:
            Formatted string suitable for Jira comments or reports
        """
        lines = [
            "**Ambiguity Analysis Summary**",
            "",
            f"Total ambiguities found: {results['total_count']}",
            f"- High severity: {results['severity_breakdown']['high']}",
            f"- Medium severity: {results['severity_breakdown']['medium']}",
            f"- Low severity: {results['severity_breakdown']['low']}",
            "",
        ]

        if results['total_count'] > 0:
            lines.extend([
                "**Top Issues**:",
                "",
            ])

            # Show top 5 by severity
            all_findings = results["layer1_results"] + results["layer3_results"]
            sorted_findings = sorted(
                all_findings,
                key=lambda x: {"high": 3, "medium": 2, "low": 1}.get(x["severity"], 0),
                reverse=True
            )[:5]

            for i, finding in enumerate(sorted_findings, 1):
                lines.append(f"{i}. [{finding['severity'].upper()}] {finding['description']}")
                if finding.get("fix"):
                    lines.append(f"   Fix: {finding['fix']}")
                lines.append("")

        if results["suggestions"]:
            lines.extend([
                "**Recommendations**:",
                "",
            ])
            for suggestion in results["suggestions"]:
                lines.append(f"- {suggestion}")

        return "\n".join(lines)


# Singleton
_detector = None


def get_ambiguity_detector() -> AmbiguityDetector:
    """Get or create AmbiguityDetector singleton"""
    global _detector
    if _detector is None:
        _detector = AmbiguityDetector()
    return _detector
