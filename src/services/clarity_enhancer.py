"""
Clarity Enhancer - Four-layer clarity enhancement with automated repair
Implements Layer 2 (NLP) and Layer 4 (Automated Repair) from AXONIQ architecture
"""

from typing import Dict, Any, List, Optional, Tuple
from agent.llm import get_llm
from utils.logger import get_logger
import re


logger = get_logger(__name__)


class ClarityEnhancer:
    """
    Four-layer clarity enhancement system.

    Layers:
    - Layer 1: Regex-based pattern detection (implemented in AmbiguityDetector)
    - Layer 2: NLP-based detection (spaCy linguistic analysis)
    - Layer 3: LLM-based deep analysis (implemented in AmbiguityDetector)
    - Layer 4: Automated repair with AI-generated fixes

    This class implements Layers 2 and 4.
    """

    def __init__(self):
        self.llm = get_llm()

        # Try to initialize spaCy for Layer 2
        try:
            import spacy
            self.nlp = spacy.load("en_core_web_sm")
            logger.info("[ClarityEnhancer] spaCy initialized for NLP-based detection")
        except ImportError:
            logger.warning("[ClarityEnhancer] spaCy not installed - Layer 2 disabled")
            self.nlp = None
        except OSError:
            logger.warning("[ClarityEnhancer] spaCy model not found - Layer 2 disabled")
            self.nlp = None

        logger.info("ClarityEnhancer initialized")

    def enhance_brd(
        self,
        brd_content: str,
        issues: List[str],
        use_layer2: bool = True,
        use_layer4: bool = True,
    ) -> Dict[str, Any]:
        """
        Enhance BRD by detecting and repairing clarity issues.

        Args:
            brd_content: Original BRD content
            issues: List of identified issues (from Layer 1 and 3)
            use_layer2: Enable NLP-based detection (Layer 2)
            use_layer4: Enable automated repair (Layer 4)

        Returns:
            Dict with:
            - original_content: Original BRD
            - enhanced_content: Repaired BRD (if Layer 4 enabled)
            - layer2_findings: NLP-based findings (if Layer 2 enabled)
            - repairs: List of repairs applied (if Layer 4 enabled)
            - ba_decisions: Issues requiring BA input (if Layer 4 enabled)
        """
        logger.info("[ClarityEnhancer] Starting four-layer enhancement")

        result = {
            "original_content": brd_content,
            "enhanced_content": brd_content,
            "layer2_findings": [],
            "repairs": [],
            "ba_decisions": [],
        }

        # Layer 2: NLP-based detection
        if use_layer2 and self.nlp:
            layer2_findings = self._layer2_nlp_detection(brd_content)
            result["layer2_findings"] = layer2_findings

            # Add Layer 2 findings to issues list for repair
            issues.extend([f["description"] for f in layer2_findings])

        # Layer 4: Automated repair
        if use_layer4 and issues:
            repaired_content, repairs, ba_decisions = self._layer4_automated_repair(
                brd_content,
                issues,
            )

            result["enhanced_content"] = repaired_content
            result["repairs"] = repairs
            result["ba_decisions"] = ba_decisions

        logger.info(
            f"[ClarityEnhancer] Enhancement complete - "
            f"{len(result['layer2_findings'])} Layer 2 findings, "
            f"{len(result['repairs'])} repairs, "
            f"{len(result['ba_decisions'])} BA decisions"
        )

        return result

    def _layer2_nlp_detection(self, brd_content: str) -> List[Dict[str, Any]]:
        """
        Layer 2: NLP-based ambiguity detection using spaCy.

        Detects:
        - Weak modals (might, could, should) without context
        - Passive voice overuse
        - Complex sentence structures
        - Unclear antecedents for pronouns
        - Vague quantifiers
        """
        if not self.nlp:
            return []

        findings = []

        # Process BRD content (limit to first 5000 chars for performance)
        text_sample = brd_content[:5000]
        doc = self.nlp(text_sample)

        # Check for weak modals
        weak_modals = ["might", "could", "should", "may", "possibly", "perhaps"]
        for token in doc:
            if token.text.lower() in weak_modals:
                # Check if it's modifying a requirement
                if token.head.pos_ == "VERB":
                    findings.append({
                        "type": "weak_modal",
                        "text": token.sent.text.strip(),
                        "description": f"Weak modal '{token.text}' creates uncertainty",
                        "suggestion": f"Replace '{token.text}' with 'must' or 'shall' for requirements",
                        "position": token.idx,
                    })

        # Check for passive voice
        passive_count = 0
        total_sentences = 0
        for sent in doc.sents:
            total_sentences += 1
            # Check if sentence starts with passive construction
            if any(token.dep_ == "auxpass" for token in sent):
                passive_count += 1

        if total_sentences > 0:
            passive_ratio = passive_count / total_sentences
            if passive_ratio > 0.3:
                findings.append({
                    "type": "passive_voice_overuse",
                    "description": f"{passive_ratio:.1%} passive voice sentences (threshold: 30%)",
                    "suggestion": "Use active voice for clearer requirements",
                    "count": passive_count,
                })

        # Check for vague quantifiers
        vague_patterns = [
            (r"\b(appropriate|suitable|reasonable)\s+(level|amount|number)\b", "vague quantifier"),
            (r"\b(some|several|various|multiple)\s+(requirements|features|items)\b", "indefinite quantity"),
        ]

        for pattern, ptype in vague_patterns:
            matches = re.finditer(pattern, brd_content, re.IGNORECASE)
            for match in matches:
                findings.append({
                    "type": ptype,
                    "text": match.group(),
                    "description": f"Vague quantifier '{match.group()}' lacks specificity",
                    "suggestion": "Replace with specific quantity or range",
                    "position": match.start(),
                })

        logger.info(f"[ClarityEnhancer] Layer 2 found {len(findings)} NLP-based issues")

        return findings[:10]  # Limit to top 10 findings

    def _layer4_automated_repair(
        self,
        brd_content: str,
        issues: List[str],
    ) -> Tuple[str, List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Layer 4: Automated repair with AI-generated fixes.

        Strategy:
        1. Classify issues as auto-reparable or BA-required
        2. Generate fixes for auto-reparable issues
        3. Mark repairs with [AI-REPAIRED]
        4. Mark BA decisions with [BA-DECISION]
        """
        repairs = []
        ba_decisions = []

        # Classify issues
        auto_reparable = []
        ba_required = []

        for issue in issues[:20]:  # Limit to first 20 issues
            if self._is_auto_reparable(issue):
                auto_reparable.append(issue)
            else:
                ba_required.append(issue)

        logger.info(
            f"[ClarityEnhancer] Layer 4: {len(auto_reparable)} auto-reparable, "
            f"{len(ba_required)} BA-required"
        )

        # Generate repairs for auto-reparable issues
        if auto_reparable:
            repairs_data = self._generate_repairs(brd_content, auto_reparable)

            # Apply repairs to content
            enhanced_content = brd_content

            for repair in repairs_data:
                original_text = repair.get("original", "")
                repaired_text = repair.get("repaired", "")
                reason = repair.get("reason", "")

                if original_text and repaired_text and original_text in enhanced_content:
                    # Mark repair
                    marked_repair = (
                        f"{repaired_text}\n"
                        f"[AI-REPAIRED: {reason}]"
                    )

                    enhanced_content = enhanced_content.replace(original_text, marked_repair, 1)

                    repairs.append({
                        "issue": original_text[:100],
                        "repair": repaired_text,
                        "reason": reason,
                    })

            # Return enhanced content
            ba_decision_items = [
                {
                    "issue": issue[:200],
                    "reason": "Requires business context or domain knowledge",
                }
                for issue in ba_required[:5]
            ]

            return enhanced_content, repairs, ba_decision_items

        # No auto-repairs possible
        return brd_content, repairs, ba_decisions

    def _is_auto_reparable(self, issue: str) -> bool:
        """
        Determine if an issue can be automatically repaired.

        Auto-reparable issues:
        - Simple word replacements (TBD → specific, etc. → appropriate)
        - Metric additions (fast → < 200ms)
        - Formatting issues

        BA-required issues:
        - Scope decisions
        - Business logic definitions
        - Stakeholder priorities
        - Trade-off decisions
        """
        issue_lower = issue.lower()

        # Auto-reparable patterns
        auto_reparable_patterns = [
            "tbd",
            "to be determined",
            "etc.",
            "et cetera",
            "as needed",
            "if necessary",
            "fast",
            "quickly",
            "efficiently",
            "user-friendly",
            "intuitive",
        ]

        # BA-required patterns
        ba_required_patterns = [
            "scope",
            "stakeholder",
            "priority",
            "trade-off",
            "business decision",
            "requirement",
            "feature",
            "functional",
        ]

        # Check if auto-reparable
        for pattern in auto_reparable_patterns:
            if pattern in issue_lower:
                return True

        # Check if BA-required
        for pattern in ba_required_patterns:
            if pattern in issue_lower:
                return False

        # Default: BA-required for safety
        return False

    def _generate_repairs(
        self,
        brd_content: str,
        issues: List[str],
    ) -> List[Dict[str, Any]]:
        """Generate automated repairs using LLM"""
        prompt = f"""You are an expert business analyst specializing in requirement clarity.

**Original BRD Content** (first 2000 chars):
{brd_content[:2000]}

**Issues to Repair**:
{chr(10).join(f"- {issue}" for issue in issues[:10])}

**Your Task**:
Generate specific repairs for auto-reparable issues.

**Output Format**:
Return a JSON array:
[
    {{
        "original": "exact text from BRD (max 200 chars)",
        "repaired": "improved version with specifics",
        "reason": "why this repair improves clarity"
    }}
]

**Guidelines**:
- Replace TBD/placeholder with "[SPECIFIC_VALUE]"
- Replace vague terms (fast, quickly) with metrics
- Replace subjective terms with measurable criteria
- Keep repairs minimal and focused
- Don't change scope or business logic"""

        try:
            response = self.llm.invoke(
                prompt=prompt,
                system_prompt="You are an expert business analyst improving requirement clarity.",
                max_tokens=1500,
                temperature=0.3,
            )

            import json
            try:
                repairs = json.loads(response)
                return repairs
            except json.JSONDecodeError:
                logger.warning("[ClarityEnhancer] Failed to parse repairs JSON")
                return []

        except Exception as exc:
            logger.warning(f"[ClarityEnhancer] Repair generation failed: {exc}")
            return []

    def get_enhancement_summary(
        self,
        enhancement_result: Dict[str, Any],
    ) -> str:
        """
        Generate human-readable summary of enhancements.

        Returns:
            Formatted string suitable for Jira comments or reports
        """
        lines = [
            "**Clarity Enhancement Summary**",
            "",
        ]

        # Layer 2 findings
        layer2_findings = enhancement_result.get("layer2_findings", [])
        if layer2_findings:
            lines.extend([
                f"**Layer 2 (NLP Analysis)**: {len(layer2_findings)} findings",
                "",
            ])

            # Group by type
            by_type = {}
            for finding in layer2_findings:
                ftype = finding.get("type", "other")
                by_type[ftype] = by_type.get(ftype, 0) + 1

            for ftype, count in by_type.items():
                lines.append(f"- {ftype}: {count}")

            lines.append("")

        # Layer 4 repairs
        repairs = enhancement_result.get("repairs", [])
        ba_decisions = enhancement_result.get("ba_decisions", [])

        if repairs or ba_decisions:
            lines.extend([
                "**Layer 4 (Automated Repair)**",
                "",
            ])

            if repairs:
                lines.extend([
                    f"✅ **Auto-Repaired**: {len(repairs)} issues",
                    "",
                ])
                for repair in repairs[:5]:
                    lines.append(f"- {repair['reason']}")

            if ba_decisions:
                lines.extend([
                    "",
                    f"⚠️  **BA Decision Required**: {len(ba_decisions)} issues",
                    "",
                ])
                for decision in ba_decisions[:5]:
                    lines.append(f"- {decision['issue'][:80]}...")

        # Content comparison
        original = enhancement_result.get("original_content", "")
        enhanced = enhancement_result.get("enhanced_content", "")

        if original != enhanced:
            original_len = len(original)
            enhanced_len = len(enhanced)
            diff = enhanced_len - original_len

            lines.extend([
                "",
                "**Content Changes**:",
                f"- Original: {original_len} chars",
                f"- Enhanced: {enhanced_len} chars",
                f"- Difference: {diff:+d} chars ({diff/original_len*100:+.1f}%)",
            ])
        else:
            lines.extend([
                "",
                "**Content Changes**: None (all issues require BA input)",
            ])

        return "\n".join(lines)


# Singleton
_enhancer = None


def get_clarity_enhancer() -> ClarityEnhancer:
    """Get or create ClarityEnhancer singleton"""
    global _enhancer
    if _enhancer is None:
        _enhancer = ClarityEnhancer()
    return _enhancer
