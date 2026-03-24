"""
Clarity Scorer - Six-dimensional BRD quality assessment
Implements clarity scoring from AXONIQ architecture
"""

from typing import Dict, Any, List, Optional
from enum import Enum
from agent.llm import get_llm
from utils.logger import get_logger


logger = get_logger(__name__)


class Verdict(Enum):
    """Clarity verdict levels"""
    GREEN = "GREEN"      # Score >= 80: High quality, ready for development
    AMBER = "AMBER"      # Score 60-79: Acceptable with minor improvements needed
    RED = "RED"          # Score < 60: Significant gaps, requires revision


class ClarityScorer:
    """
    Six-dimensional clarity scoring for BRDs.

    Dimensions:
    1. Completeness: All required sections present and substantive
    2. Unambiguity: Clear, specific language without vagueness
    3. Consistency: No contradictions within the document
    4. Testability: Requirements can be verified with pass/fail criteria
    5. Traceability: Each requirement links to source ticket/context
    6. Historical Alignment: Aligns with organizational patterns from Historian
    """

    def __init__(self):
        self.llm = get_llm()
        logger.info("ClarityScorer initialized")

    def score_brd(
        self,
        brd_content: str,
        jira_data: Dict[str, Any],
        template: Dict[str, Any],
        historical_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Calculate six-dimensional clarity scores.

        Args:
            brd_content: Generated BRD content (markdown)
            jira_data: Jira ticket data
            template: Template structure used
            historical_context: Optional Historian query results

        Returns:
            Dict with:
            - scores: Dict of dimension -> score (0-100)
            - overall_score: Average of all dimensions (0-100)
            - verdict: GREEN/AMBER/RED
            - issues: List of identified issues
            - recommendations: List of improvement suggestions
        """
        logger.info("[ClarityScorer] Starting six-dimensional analysis")

        # Initialize scores
        scores = {
            "completeness": 0.0,
            "unambiguity": 0.0,
            "consistency": 0.0,
            "testability": 0.0,
            "traceability": 0.0,
            "historical_alignment": 0.0,
        }

        issues = []
        recommendations = []

        # Dimension 1: Completeness
        completeness_score, completeness_issues = self._assess_completeness(
            brd_content, template
        )
        scores["completeness"] = completeness_score
        issues.extend(completeness_issues)

        # Dimension 2: Unambiguity
        unambiguity_score, unambiguity_issues = self._assess_unambiguity(brd_content)
        scores["unambiguity"] = unambiguity_score
        issues.extend(unambiguity_issues)

        # Dimension 3: Consistency
        consistency_score, consistency_issues = self._assess_consistency(brd_content)
        scores["consistency"] = consistency_score
        issues.extend(consistency_issues)

        # Dimension 4: Testability
        testability_score, testability_issues = self._assess_testability(brd_content)
        scores["testability"] = testability_score
        issues.extend(testability_issues)

        # Dimension 5: Traceability
        traceability_score = self._assess_traceability(brd_content, jira_data)
        scores["traceability"] = traceability_score

        # Dimension 6: Historical Alignment
        hist_alignment_score = self._assess_historical_alignment(
            brd_content, historical_context
        )
        scores["historical_alignment"] = hist_alignment_score

        # Calculate overall score (weighted average)
        overall_score = self._calculate_overall_score(scores)

        # Determine verdict
        verdict = self._determine_verdict(overall_score)

        # Generate recommendations
        recommendations = self._generate_recommendations(scores, issues)

        result = {
            "scores": scores,
            "overall_score": round(overall_score, 1),
            "verdict": verdict.value,
            "issues": issues,
            "recommendations": recommendations,
        }

        logger.info(
            f"[ClarityScorer] Analysis complete - "
            f"Overall: {overall_score:.1f}, Verdict: {verdict.value}"
        )

        return result

    def _assess_completeness(
        self, brd_content: str, template: Dict[str, Any]
    ) -> tuple[float, List[str]]:
        """
        Assess completeness: Are all required sections present and substantive?

        Returns:
            (score, issues) tuple
        """
        issues = []
        sections = template.get("sections", [])
        required_sections = [s.get("heading") for s in sections if s.get("type") != "BA-TO-FILL"]

        present_sections = []
        missing_sections = []

        for section_heading in required_sections:
            # Check if section exists in BRD
            section_exists = f"## {section_heading}" in brd_content

            if section_exists:
                # Check if section has substantive content (not just header)
                section_start = brd_content.find(f"## {section_heading}")
                next_section = brd_content.find("\n## ", section_start + 1)

                if next_section == -1:
                    section_content = brd_content[section_start:]
                else:
                    section_content = brd_content[section_start:next_section]

                # Count substantive lines (non-empty, non-header)
                lines = [
                    line.strip()
                    for line in section_content.split("\n")
                    if line.strip() and not line.strip().startswith("#")
                ]

                if len(lines) > 2:
                    present_sections.append(section_heading)
                else:
                    issues.append(
                        f"Section '{section_heading}' exists but lacks substantive content"
                    )
            else:
                missing_sections.append(section_heading)

        if missing_sections:
            issues.append(f"Missing required sections: {', '.join(missing_sections)}")

        # Score: 100 if all present, 0 if none
        score = (len(present_sections) / len(required_sections)) * 100 if required_sections else 100

        return round(score, 1), issues

    def _assess_unambiguity(self, brd_content: str) -> tuple[float, List[str]]:
        """
        Assess unambiguity: Is language clear and specific?

        Uses Layer 1 (regex patterns) + Layer 3 (LLM analysis)
        """
        # Convert list format to string if needed (for new BRD format)
        if isinstance(brd_content, list):
            text_parts = []
            for section in brd_content:
                if isinstance(section, dict):
                    heading = section.get('heading', '')
                    content = section.get('content', '')
                    section_type = section.get('type', 'text')
                    data = section.get('data', {})

                    if section_type == 'table':
                        # Convert table to text representation
                        if data.get('headers'):
                            text_parts.append(f"## {heading}")
                            # Header row
                            text_parts.append(" | ".join(str(h) for h in data['headers']))
                            # Data rows
                            for row in data.get('rows', []):
                                text_parts.append(" | ".join(str(cell) for cell in row))
                    else:
                        # Text content
                        if heading:
                            text_parts.append(f"## {heading}")
                        if content:
                            text_parts.append(content)
                else:
                    # String sections
                    text_parts.append(str(section))
            brd_content = "\n\n".join(text_parts)

        issues = []

        # Layer 1: Pattern-based ambiguity detection
        ambiguous_patterns = {
            r"\b(tbd|to be determined|to be defined|tbc)\b": "Uses TBD placeholders",
            r"\b(etc\.?|et cetera)\b": "Uses vague 'etc.' references",
            r"\b(appropriate|suitable|relevant|reasonable|some|various)\s+(requirements|criteria|measures)\b": "Vague qualifiers",
            r"\b(as needed|if necessary|where appropriate)\b": "Conditional language without specifics",
            r"\b(fast|quickly|efficiently|responsive|scalable)\b(?!\s+(than|compared to))": "Subjective performance claims",
            r"\b(user-friendly|intuitive|easy to use|seamless)\b": "Subjective UX claims without metrics",
            r"\b(might|could|should|may|perhaps|possibly)\s+\w+\s+(requirement|feature)\b": "Uncertain language",
        }

        import re
        found_patterns = []

        for pattern, description in ambiguous_patterns.items():
            matches = re.findall(pattern, brd_content, re.IGNORECASE)
            if matches:
                found_patterns.append(f"{description} ({len(matches)} occurrence(s))")

        issues.extend(found_patterns)

        # Layer 3: LLM-based deep ambiguity detection
        llm_issues = self._llm_detect_ambiguity(brd_content)
        issues.extend(llm_issues)

        # Score: Base 100, subtract 5 per ambiguity issue (min 0)
        score = max(0, 100 - (len(issues) * 5))

        return round(score, 1), issues

    def _llm_detect_ambiguity(self, brd_content: str) -> List[str]:
        """Use LLM to detect subtle ambiguities"""

        # Convert list format to string if needed (for new BRD format)
        if isinstance(brd_content, list):
            text_parts = []
            for section in brd_content:
                if isinstance(section, dict):
                    heading = section.get('heading', '')
                    content = section.get('content', '')
                    section_type = section.get('type', 'text')
                    data = section.get('data', {})

                    if section_type == 'table':
                        # Convert table to text representation
                        if data.get('headers'):
                            text_parts.append(f"## {heading}")
                            text_parts.append(" | ".join(str(h) for h in data['headers']))
                            for row in data.get('rows', []):
                                text_parts.append(" | ".join(str(cell) for cell in row))
                    else:
                        # Text content
                        if heading:
                            text_parts.append(f"## {heading}")
                        if content:
                            text_parts.append(content)
                else:
                    # String sections
                    text_parts.append(str(section))
            brd_content = "\n\n".join(text_parts)

        prompt = f"""Analyze this Business Requirements Document for ambiguity issues.

**BRD Content** (first 2000 chars):
{brd_content[:2000]}

**Your Task**:
Identify specific sentences or phrases that are ambiguous, vague, or open to multiple interpretations.

**Focus Areas**:
1. Requirements with multiple valid interpretations
2. Missing quantifiers or metrics (e.g., "fast" without numbers)
3. Unclear scope boundaries
4. Undefined terms or acronyms
5. Contradictory or conflicting statements

**Output Format**:
Return a JSON array of issues:
[
    {{"quote": "exact text from BRD", "issue": "why it's ambiguous", "suggestion": "how to fix"}}
]

If no ambiguities found, return an empty array: []"""

        try:
            response = self.llm.invoke(
                prompt=prompt,
                system_prompt="You are an expert business analyst analyzing requirement clarity.",
                max_tokens=1000,
                temperature=0.3,
            )

            # Parse LLM response
            import json
            try:
                llm_issues = json.loads(response)
                return [f"{issue.get('quote', '')[:50]}... - {issue.get('issue', '')}" for issue in llm_issues]
            except json.JSONDecodeError:
                # Fallback: extract lines that look like issues
                lines = response.split("\n")
                return [line.strip("- ") for line in lines if line.strip() and not line.startswith("[")]

        except Exception as exc:
            logger.warning(f"LLM ambiguity detection failed: {exc}")
            return []

    def _assess_consistency(self, brd_content: str) -> tuple[float, List[str]]:
        """
        Assess consistency: Are there contradictions within the document?

        Uses LLM-based analysis
        """
        issues = []

        prompt = f"""Analyze this Business Requirements Document for consistency issues.

**BRD Content**:
{brd_content[:3000]}

**Your Task**:
Identify contradictions, conflicts, or inconsistencies.

**Focus Areas**:
1. Contradictory requirements (e.g., "must be fast" vs "no performance requirements")
2. Scope conflicts (in-scope items that contradict out-of-scope)
3. Stakeholder conflicts (conflicting user needs)
4. Technical constraints that conflict with functional requirements
5. Timeline or resource contradictions

**Output Format**:
Return a JSON array of issues:
[
    {{"conflict": "description of conflict", "quotes": ["quote1", "quote2"], "resolution": "how to resolve"}}
]

If no inconsistencies found, return an empty array: []"""

        try:
            response = self.llm.invoke(
                prompt=prompt,
                system_prompt="You are an expert business analyst checking document consistency.",
                max_tokens=1000,
                temperature=0.3,
            )

            import json
            try:
                consistency_issues = json.loads(response)
                issues = [issue.get("conflict", "") for issue in consistency_issues]
            except json.JSONDecodeError:
                # Fallback
                lines = response.split("\n")
                issues = [line.strip("- ") for line in lines if line.strip() and not line.startswith("[")]

        except Exception as exc:
            logger.warning(f"LLM consistency detection failed: {exc}")

        # Score: Base 100, subtract 10 per consistency issue (min 0)
        score = max(0, 100 - (len(issues) * 10))

        return round(score, 1), issues

    def _assess_testability(self, brd_content: str) -> tuple[float, List[str]]:
        """
        Assess testability: Can requirements be verified with pass/fail criteria?

        Analyzes acceptance criteria and requirement specificity
        """
        issues = []

        # Check for acceptance criteria section
        has_acceptance_criteria = "## Acceptance Criteria" in brd_content or "### Acceptance Criteria" in brd_content

        if not has_acceptance_criteria:
            issues.append("No Acceptance Criteria section found")
            return 0.0, issues

        # Extract acceptance criteria
        ac_section_match = brd_content.find("## Acceptance Criteria")
        if ac_section_match == -1:
            ac_section_match = brd_content.find("### Acceptance Criteria")

        if ac_section_match != -1:
            # Get AC content
            next_section = brd_content.find("\n## ", ac_section_match + 1)
            if next_section == -1:
                ac_content = brd_content[ac_section_match:]
            else:
                ac_content = brd_content[ac_section_match:next_section]

            # Count criteria
            criteria = [line.strip() for line in ac_content.split("\n") if line.strip().startswith(("- ", "* ", "• "))]

            if len(criteria) < 3:
                issues.append(f"Too few acceptance criteria ({len(criteria)} found)")

            # Check for testable language (must, shall, should vs may, could)
            import re
            testable_count = 0
            for criterion in criteria:
                if re.search(r"\b(must|shall|required|verify|validate|confirm)\b", criterion, re.IGNORECASE):
                    testable_count += 1
                else:
                    issues.append(f"Criterion lacks testable language: {criterion[:60]}...")

            if criteria:
                testability_ratio = testable_count / len(criteria)
                score = testability_ratio * 100
            else:
                score = 0.0
        else:
            score = 0.0

        return round(score, 1), issues

    def _assess_traceability(self, brd_content: str, jira_data: Dict[str, Any]) -> float:
        """
        Assess traceability: Can requirements be linked to source ticket?

        Checks for ticket references, requirement IDs, and source attribution
        """
        score = 100.0  # Start with full score

        # Check for ticket reference in document
        issue_key = jira_data.get("issue_key", "")
        if issue_key and issue_key in brd_content:
            score += 0  # Good - ticket referenced
        else:
            score -= 20  # Missing ticket reference

        # Check for requirement IDs (e.g., BRD-001, BRD-002)
        import re
        req_ids = re.findall(r'\bBRD[-\s]?\d+\b', brd_content, re.IGNORECASE)
        if len(req_ids) >= 3:
            score += 0  # Good - has requirement IDs
        else:
            score -= 10  # Missing requirement IDs

        # Check for section referencing acceptance criteria
        if "acceptance criteria" in brd_content.lower():
            # Check if requirements section references AC
            req_section = brd_content.find("## Requirements")
            ac_section = brd_content.find("## Acceptance Criteria")

            if req_section != -1 and ac_section != -1:
                # If both exist, check if Requirements section is before AC (logical flow)
                if req_section < ac_section:
                    score += 0  # Good flow
                else:
                    score -= 10  # Poor flow

        return max(0, round(score, 1))

    def _assess_historical_alignment(
        self, brd_content: str, historical_context: Optional[Dict[str, Any]]
    ) -> float:
        """
        Assess alignment with organizational patterns from Historian.

        Evaluates:
        1. Similarity to historical BRD structures
        2. Use of organizational terminology
        3. Alignment with scope boundary patterns
        4. Consistency with resolution patterns
        """
        if not historical_context:
            # No historical data available - return neutral score
            return 75.0

        score = 100.0
        deductions = 0

        # Check for similar BRDs (positive: structure alignment)
        similar_brds = historical_context.get("similar_brds", [])
        if similar_brds:
            logger.info(f"[ClarityScorer] Found {len(similar_brds)} similar BRDs for alignment")
            # Having similar BRDs is good - indicates alignment
            pass
        else:
            # No similar BRDs found - could indicate unique requirement or misalignment
            deductions += 10
            logger.info("[ClarityScorer] No similar BRDs found - potential misalignment")

        # Check for terminology usage (positive: uses org terminology)
        terminology = historical_context.get("terminology", {})
        if terminology:
            # Check if BRD uses organizational terminology
            brd_lower = brd_content.lower()

            terms_used = 0
            total_terms = 0

            for category, terms in terminology.items():
                if isinstance(terms, list):
                    for term in terms:
                        total_terms += 1
                        if term.lower() in brd_lower:
                            terms_used += 1

            if total_terms > 0:
                terminology_ratio = terms_used / total_terms
                if terminology_ratio < 0.3:
                    # Low terminology usage
                    deductions += 15
                    logger.info(f"[ClarityScorer] Low terminology usage: {terminology_ratio:.1%}")

        # Check for scope boundaries (positive: follows scope patterns)
        scope_boundaries = historical_context.get("scope_boundaries", {})
        if scope_boundaries:
            # Check if BRD has scope section
            has_scope = "## Scope" in brd_content or "### Scope" in brd_content

            if not has_scope:
                deductions += 10
                logger.info("[ClarityScorer] Missing scope section")

        # Check for pattern recommendations (negative: ignored recommendations)
        recommendations = historical_context.get("recommendations", [])
        if recommendations:
            # If we have recommendations but BRD doesn't follow them, deduct
            # For now, just log this
            logger.info(f"[ClarityScorer] {len(recommendations)} pattern recommendations available")

        final_score = max(0, score - deductions)

        logger.info(
            f"[ClarityScorer] Historical alignment score: {final_score:.1f} "
            f"(deductions: {deductions})"
        )

        return round(final_score, 1)

    def _calculate_overall_score(self, scores: Dict[str, float]) -> float:
        """
        Calculate overall score from dimension scores.

        Weighting:
        - Completeness: 20%
        - Unambiguity: 25%
        - Consistency: 15%
        - Testability: 20%
        - Traceability: 10%
        - Historical Alignment: 10%
        """
        weights = {
            "completeness": 0.20,
            "unambiguity": 0.25,
            "consistency": 0.15,
            "testability": 0.20,
            "traceability": 0.10,
            "historical_alignment": 0.10,
        }

        weighted_sum = sum(scores[dim] * weights[dim] for dim in scores)
        return round(weighted_sum, 1)

    def _determine_verdict(self, overall_score: float) -> Verdict:
        """Determine verdict from overall score"""
        if overall_score >= 80:
            return Verdict.GREEN
        elif overall_score >= 60:
            return Verdict.AMBER
        else:
            return Verdict.RED

    def _generate_recommendations(
        self, scores: Dict[str, float], issues: List[str]
    ) -> List[str]:
        """Generate actionable recommendations based on scores and issues"""
        recommendations = []

        # Priority recommendations based on lowest scores
        sorted_dimensions = sorted(scores.items(), key=lambda x: x[1])

        for dimension, score in sorted_dimensions[:3]:
            if score < 70:
                if dimension == "completeness":
                    recommendations.append(
                        "Add missing sections and expand sparse sections with more detail"
                    )
                elif dimension == "unambiguity":
                    recommendations.append(
                        "Replace vague terms (TBD, etc., appropriate) with specific details"
                    )
                elif dimension == "consistency":
                    recommendations.append(
                        "Review for contradictions and resolve conflicting requirements"
                    )
                elif dimension == "testability":
                    recommendations.append(
                        "Add more acceptance criteria with clear pass/fail conditions"
                    )
                elif dimension == "traceability":
                    recommendations.append(
                        "Add requirement IDs and link each requirement to source ticket"
                    )
                elif dimension == "historical_alignment":
                    recommendations.append(
                        "Align terminology and structure with organizational BRD standards"
                    )

        # Limit to top 5 recommendations
        return recommendations[:5]


# Singleton
_scorer = None


def get_clarity_scorer() -> ClarityScorer:
    """Get or create ClarityScorer singleton"""
    global _scorer
    if _scorer is None:
        _scorer = ClarityScorer()
    return _scorer
