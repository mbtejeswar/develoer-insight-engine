"""
BRD Historian - Historical BRD pattern retrieval and analysis
Leverages RARA retrieval system for BRD-specific pattern matching
"""

from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
from datetime import datetime

from retrieval.ticket_store import get_ticket_store
from agent.llm import get_llm
from utils.logger import get_logger


logger = get_logger(__name__)


class BRDHistorian:
    """
    BRD-specific historical pattern retrieval.

    Query Types:
    - BRD_PATTERN: Find similar BRD structures and templates
    - RESOLUTION_PATTERN: Find how similar requirements were resolved
    - SCOPE_BOUNDARY: Find scope examples and boundary definitions
    - TERMINOLOGY: Find organizational terminology and conventions
    """

    def __init__(self, store_path: str = "state/brd_historian"):
        self.store = get_ticket_store()
        self.llm = get_llm()
        self.store_path = Path(store_path)
        self.store_path.mkdir(parents=True, exist_ok=True)

        logger.info("BRDHistorian initialized")

    def index_brd(
        self,
        issue_key: str,
        brd_content: str,
        jira_data: Dict[str, Any],
        clarity_score: Optional[float] = None,
    ) -> None:
        """
        Index a generated BRD for future retrieval.

        Args:
            issue_key: Jira ticket key
            brd_content: Generated BRD content (markdown)
            jira_data: Jira ticket data
            clarity_score: Optional clarity score
        """
        # Create searchable text from BRD
        searchable_text = self._create_searchable_brd(brd_content, jira_data)

        # Metadata for filtering
        metadata = {
            "issue_key": issue_key,
            "issuetype": jira_data.get("issuetype", ""),
            "priority": jira_data.get("priority", ""),
            "components": jira_data.get("components", []),
            "labels": jira_data.get("labels", []),
            "clarity_score": clarity_score or 0,
            "generated_at": datetime.now().isoformat(),
            "doc_type": "brd",
        }

        # Index in ticket store (reuse existing infrastructure)
        self.store.upsert(
            issue_key=f"BRD-{issue_key}",
            text=searchable_text,
            metadata=metadata,
        )

        logger.info(f"[Historian] Indexed BRD for {issue_key}")

        # Save full BRD content for pattern extraction
        self._save_brd_content(issue_key, brd_content, jira_data)

    def query_similar_brds(
        self,
        jira_data: Dict[str, Any],
        top_k: int = 3,
        min_score: float = 0.3,
    ) -> List[Dict[str, Any]]:
        """
        Find similar BRDs based on ticket context (BRD_PATTERN query).

        Args:
            jira_data: Current ticket data
            top_k: Number of similar BRDs to return
            min_score: Minimum similarity score threshold

        Returns:
            List of similar BRDs with metadata
        """
        query_text = self._create_brd_query(jira_data)

        # Retrieve similar documents
        candidates = self.store.retrieve(query_text, top_k=top_k * 2)

        # Filter for BRD documents only
        brd_candidates = [
            c for c in candidates
            if c.get("metadata", {}).get("doc_type") == "brd"
            and c.get("rrf_score", 0) >= min_score
        ][:top_k]

        logger.info(
            f"[Historian] Found {len(brd_candidates)} similar BRDs for {jira_data.get('issue_key')}"
        )

        return brd_candidates

    def query_resolution_patterns(
        self,
        requirement_text: str,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Find how similar requirements were resolved in the past (RESOLUTION_PATTERN query).

        Args:
            requirement_text: Requirement description
            top_k: Number of patterns to return

        Returns:
            List of resolution patterns with examples
        """
        query = f"""How was this requirement resolved?

Requirement: {requirement_text}

Search for similar requirements that were implemented and how they were resolved."""

        candidates = self.store.retrieve(query, top_k=top_k)

        # Enhance with LLM extraction of resolution patterns
        patterns = self._extract_resolution_patterns(candidates)

        logger.info(f"[Historian] Found {len(patterns)} resolution patterns")

        return patterns

    def query_scope_boundaries(
        self,
        domain: str,
        requirement_type: str,
        top_k: int = 3,
    ) -> Dict[str, Any]:
        """
        Find scope boundary examples for a domain (SCOPE_BOUNDARY query).

        Args:
            domain: Business domain (e.g., "reconciliation", "reporting")
            requirement_type: Type of requirement (e.g., "functional", "non-functional")

        Returns:
            Dict with in_scope and out_of_scope examples
        """
        query = f"""Scope boundaries for {domain} {requirement_type} requirements.

What is typically IN-SCOPE and OUT-OF-SCOPE for {domain} features?"""

        candidates = self.store.retrieve(query, top_k=top_k)

        # Extract scope sections from BRDs
        scope_examples = self._extract_scope_examples(candidates)

        return {
            "in_scope": scope_examples.get("in_scope", []),
            "out_of_scope": scope_examples.get("out_of_scope", []),
            "sources": [c.get("issue_key") for c in candidates],
        }

    def query_terminology(
        self,
        domain: str,
        top_k: int = 3,
    ) -> Dict[str, List[str]]:
        """
        Find organizational terminology and conventions (TERMINOLOGY query).

        Args:
            domain: Business domain
            top_k: Number of documents to search

        Returns:
            Dict mapping terminology categories to terms
        """
        query = f"""Terminology and conventions for {domain}.

Key terms, acronyms, and naming conventions used in {domain}."""

        candidates = self.store.retrieve(query, top_k=top_k)

        # Extract terminology with LLM
        terminology = self._extract_terminology(candidates, domain)

        logger.info(f"[Historian] Found {len(terminology)} terminology categories for {domain}")

        return terminology

    def get_historical_context_for_generation(
        self,
        jira_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Get comprehensive historical context for BRD generation.

        Args:
            jira_data: Current ticket data

        Returns:
            Dict with:
            - similar_brds: Similar BRD examples
            - resolution_patterns: Common resolution patterns
            - scope_boundaries: Scope examples
            - terminology: Organizational terminology
            - recommendations: Pattern-based recommendations
        """
        context = {
            "similar_brds": [],
            "resolution_patterns": [],
            "scope_boundaries": {},
            "terminology": {},
            "recommendations": [],
        }

        # Find similar BRDs
        similar_brds = self.query_similar_brds(jira_data)
        if similar_brds:
            context["similar_brds"] = similar_brds

        # Extract domain from ticket
        summary = jira_data.get("summary", "").lower()
        description = jira_data.get("description", "").lower()

        # Detect domain keywords
        domain = self._detect_domain(summary + " " + description)

        if domain:
            # Get scope boundaries for domain
            scope_boundaries = self.query_scope_boundaries(domain, "functional")
            context["scope_boundaries"] = scope_boundaries

            # Get terminology for domain
            terminology = self.query_terminology(domain)
            context["terminology"] = terminology

        # Generate recommendations based on patterns
        context["recommendations"] = self._generate_pattern_recommendations(context)

        return context

    def _create_searchable_brd(self, brd_content: str, jira_data: Dict[str, Any]) -> str:
        """Create searchable text from BRD content"""
        searchable = f"""BRD for {jira_data.get('issue_key')}

Summary: {jira_data.get('summary', '')}
Type: {jira_data.get('issuetype', '')}
Priority: {jira_data.get('priority', '')}

{brd_content[:2000]}  # First 2000 chars for searching
"""
        return searchable

    def _create_brd_query(self, jira_data: Dict[str, Any]) -> str:
        """Create query text for finding similar BRDs"""
        query = f"""Similar requirements for {jira_data.get('issuetype', '')} ticket.

Summary: {jira_data.get('summary', '')}
Description: {jira_data.get('description', '')[:500]}

Find similar business requirements documents with:
- Similar business domain
- Similar requirement type
- Similar scope or complexity
"""
        return query

    def _save_brd_content(self, issue_key: str, brd_content: str, jira_data: Dict[str, Any]) -> None:
        """Save full BRD content for pattern extraction"""
        brd_dir = self.store_path / "brds"
        brd_dir.mkdir(exist_ok=True)

        filename = f"BRD_{issue_key.replace('-', '_')}.md"
        filepath = brd_dir / filename

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"# BRD: {jira_data.get('summary', issue_key)}\n\n")
            f.write(f"**Ticket**: {issue_key}\n")
            f.write(f"**Generated**: {datetime.now().isoformat()}\n\n")
            f.write("---\n\n")
            f.write(brd_content)

    def _extract_resolution_patterns(self, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Extract resolution patterns using LLM"""
        if not candidates:
            return []

        # Build context from candidates
        context = "\n\n".join([
            f"Ticket: {c.get('issue_key')}\nContent: {c.get('text', '')[:500]}"
            for c in candidates[:3]
        ])

        prompt = f"""Analyze these historical tickets and extract common resolution patterns.

**Historical Tickets**:
{context}

**Your Task**:
Extract 3-5 common resolution patterns - how similar requirements were typically resolved.

**Output Format**:
Return a JSON array:
[
    {{
        "pattern": "name of the pattern",
        "description": "how it works",
        "example": "specific example from the tickets",
        "frequency": "how often this pattern appears"
    }}
]"""

        try:
            response = self.llm.invoke(
                prompt=prompt,
                system_prompt="You are an expert analyst of requirement resolution patterns.",
                max_tokens=1000,
                temperature=0.3,
            )

            import json
            try:
                patterns = json.loads(response)
                return patterns
            except json.JSONDecodeError:
                logger.warning("[Historian] Failed to parse resolution patterns JSON")
                return []

        except Exception as exc:
            logger.warning(f"[Historian] Resolution pattern extraction failed: {exc}")
            return []

    def _extract_scope_examples(self, candidates: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """Extract scope boundary examples from BRDs"""
        in_scope = []
        out_of_scope = []

        for candidate in candidates:
            text = candidate.get("text", "")

            # Look for scope sections
            if "## Scope" in text or "### Scope" in text:
                # Extract scope section
                scope_start = text.find("## Scope")
                if scope_start == -1:
                    scope_start = text.find("### Scope")

                scope_end = text.find("\n## ", scope_start + 1)
                if scope_end == -1:
                    scope_content = text[scope_start:]
                else:
                    scope_content = text[scope_start:scope_end]

                # Extract in-scope items
                import re
                in_items = re.findall(r'[Ii]n[-\s]*scope.*?:?\s*([^\n]*)', scope_content)
                in_scope.extend(in_items[:2])

                # Extract out-of-scope items
                out_items = re.findall(r'[Oo]ut[-\s]*of[-\s]*scope.*?:?\s*([^\n]*)', scope_content)
                out_of_scope.extend(out_items[:2])

        return {
            "in_scope": in_scope[:5],
            "out_of_scope": out_of_scope[:5],
        }

    def _extract_terminology(self, candidates: List[Dict[str, Any]], domain: str) -> Dict[str, List[str]]:
        """Extract terminology using LLM"""
        if not candidates:
            return {}

        context = "\n\n".join([
            f"Ticket: {c.get('issue_key')}\nContent: {c.get('text', '')[:500]}"
            for c in candidates[:3]
        ])

        prompt = f"""Extract terminology and conventions for {domain}.

**Context**:
{context}

**Your Task**:
Extract key terminology organized by category.

**Output Format**:
Return a JSON object:
{{
    "acronyms": ["term1", "term2"],
    "systems": ["system1", "system2"],
    "business_terms": ["term1", "term2"],
    "technical_terms": ["term1", "term2"]
}}"""

        try:
            response = self.llm.invoke(
                prompt=prompt,
                system_prompt="You are an expert in business terminology extraction.",
                max_tokens=800,
                temperature=0.3,
            )

            import json
            try:
                terminology = json.loads(response)
                return terminology
            except json.JSONDecodeError:
                logger.warning("[Historian] Failed to parse terminology JSON")
                return {}

        except Exception as exc:
            logger.warning(f"[Historian] Terminology extraction failed: {exc}")
            return {}

    def _detect_domain(self, text: str) -> Optional[str]:
        """Detect business domain from text"""
        domain_keywords = {
            "reconciliation": ["reconcil", "match", "break", "discrepanc", "calypso", "intellimatch"],
            "reporting": ["report", "dashboard", "analyt", "visual", "kpi"],
            "trading": ["trade", "order", "execut", "settlement", "clear"],
            "risk": ["risk", "exposure", "limit", "margin", "collateral"],
            "payment": ["payment", "transfer", "settlement", "clearing"],
            "integration": ["integrat", "api", "interface", "connect"],
        }

        text_lower = text.lower()

        for domain, keywords in domain_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                return domain

        return None

    # ── New query types for CodeGuard and TestGen agents ──────────────────

    def get_naming_patterns(
        self,
        code_context: str,
        language: str = "python",
        top_k: int = 3,
    ) -> List[Dict[str, Any]]:
        """
        NAMING_PATTERN query — retrieve historically approved naming
        conventions from past BRDs and indexed code review results.

        Used by CodeGuard as Tier 2 fallback (after GNN heuristics,
        before pure LLM inference) to ground review feedback in
        organisational standards.

        Args:
            code_context: Short description of the code entity
                          (e.g. "Python class for payment processing")
            language:     Programming language detected from file extension
            top_k:        Number of pattern examples to return

        Returns:
            List of dicts with keys: pattern_name, description, examples,
            language, source_ticket
        """
        query = (
            f"Naming conventions and coding standards for {language} "
            f"in the context of {code_context}. "
            "Class names, function names, variable naming rules, "
            "documentation standards, code organisation patterns."
        )

        candidates = self.store.retrieve(query, top_k=top_k * 2)

        # Filter to documents that actually mention naming
        naming_candidates = [
            c for c in candidates
            if any(
                kw in (c.get("text", "") + " " + str(c.get("metadata", {}))).lower()
                for kw in ("naming", "convention", "standard", "pattern",
                           "snake_case", "camelCase", "PascalCase", "docstring")
            )
        ][:top_k]

        if not naming_candidates:
            # Fall back to returning general BRD context
            naming_candidates = candidates[:top_k]

        patterns = self._extract_naming_patterns(naming_candidates, language)
        logger.info(
            f"[Historian] Found {len(patterns)} naming patterns for {language}"
        )
        return patterns

    def _extract_naming_patterns(
        self,
        candidates: List[Dict[str, Any]],
        language: str,
    ) -> List[Dict[str, Any]]:
        """Extract naming convention patterns using LLM."""
        if not candidates:
            return self._default_naming_patterns(language)

        context = "\n\n".join(
            f"Source: {c.get('issue_key')}\n{c.get('text', '')[:400]}"
            for c in candidates
        )

        prompt = f"""Extract naming conventions and coding standards from these organizational documents.

**Language**: {language}
**Source Documents**:
{context}

**Task**: Extract naming rules and patterns used in this organization for {language} code.

**Output Format** (JSON array):
[
  {{
    "pattern_name": "Function naming",
    "description": "Functions use snake_case with verb prefix",
    "examples": ["get_payment_status", "validate_transaction"],
    "language": "{language}"
  }}
]

If no specific conventions are found, return general {language} best practices."""

        try:
            response = self.llm.invoke(
                prompt=prompt,
                system_prompt=(
                    "You are an expert in software engineering naming conventions. "
                    "Extract concrete, actionable naming rules."
                ),
                max_tokens=800,
                temperature=0.2,
            )
            import json as _json
            start = response.find("[")
            end = response.rfind("]") + 1
            if start >= 0 and end > start:
                patterns = _json.loads(response[start:end])
                for p in patterns:
                    p.setdefault("language", language)
                    p.setdefault("source_ticket", candidates[0].get("issue_key", ""))
                return patterns
        except Exception as exc:
            logger.debug(f"[Historian] Naming pattern extraction error: {exc}")

        return self._default_naming_patterns(language)

    @staticmethod
    def _default_naming_patterns(language: str) -> List[Dict[str, Any]]:
        """Return language-specific default naming conventions."""
        defaults = {
            "python": [
                {
                    "pattern_name": "Functions / methods",
                    "description": "snake_case, verb prefix",
                    "examples": ["get_user", "process_payment", "validate_input"],
                    "language": "python",
                },
                {
                    "pattern_name": "Classes",
                    "description": "PascalCase, noun",
                    "examples": ["PaymentProcessor", "UserRepository"],
                    "language": "python",
                },
                {
                    "pattern_name": "Constants",
                    "description": "SCREAMING_SNAKE_CASE",
                    "examples": ["MAX_RETRY_COUNT", "DEFAULT_TIMEOUT"],
                    "language": "python",
                },
            ],
            "java": [
                {
                    "pattern_name": "Methods",
                    "description": "camelCase, verb prefix",
                    "examples": ["processPayment", "validateInput"],
                    "language": "java",
                },
                {
                    "pattern_name": "Classes",
                    "description": "PascalCase",
                    "examples": ["PaymentService", "UserController"],
                    "language": "java",
                },
            ],
            "javascript": [
                {
                    "pattern_name": "Functions",
                    "description": "camelCase",
                    "examples": ["fetchUserData", "handleSubmit"],
                    "language": "javascript",
                },
            ],
        }
        return defaults.get(language, defaults["python"])

    def get_test_patterns(
        self,
        issue_summary: str,
        framework: str = "pytest",
        top_k: int = 3,
    ) -> List[Dict[str, Any]]:
        """
        TEST_PATTERN query — retrieve historical test examples for the
        detected technology stack.

        Used by UnitTestGen and FunctionalTestGen to learn preferred test
        structure, naming, and assertion patterns from past tickets.

        Args:
            issue_summary: Short description of the feature being tested
            framework:     Test framework (pytest, JUnit, Jest, NUnit)
            top_k:         Number of examples to retrieve

        Returns:
            List of dicts: {pattern_name, framework, description,
                            example_code, source_ticket}
        """
        query = (
            f"Unit test patterns and examples for {framework}. "
            f"Testing {issue_summary}. "
            "Test case structure, assertion patterns, mocking, fixtures."
        )

        candidates = self.store.retrieve(query, top_k=top_k)

        patterns = []
        for c in candidates:
            patterns.append(
                {
                    "pattern_name": f"Test pattern from {c.get('issue_key', 'unknown')}",
                    "framework": framework,
                    "description": c.get("text", "")[:300],
                    "source_ticket": c.get("issue_key", ""),
                    "similarity": c.get("rrf_score", 0),
                }
            )

        if not patterns:
            patterns = self._default_test_patterns(framework)

        logger.info(
            f"[Historian] Found {len(patterns)} test patterns for {framework}"
        )
        return patterns

    @staticmethod
    def _default_test_patterns(framework: str) -> List[Dict[str, Any]]:
        """Default test patterns when no historical examples exist."""
        return [
            {
                "pattern_name": "Happy path test",
                "framework": framework,
                "description": "Test the primary success scenario with valid inputs",
                "source_ticket": "default",
            },
            {
                "pattern_name": "Edge case test",
                "framework": framework,
                "description": "Test boundary conditions and edge cases",
                "source_ticket": "default",
            },
            {
                "pattern_name": "Error / exception test",
                "framework": framework,
                "description": "Verify correct error handling for invalid inputs",
                "source_ticket": "default",
            },
        ]

    def _generate_pattern_recommendations(self, context: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on historical patterns"""
        recommendations = []

        # Check for similar BRDs
        if context.get("similar_brds"):
            count = len(context["similar_brds"])
            recommendations.append(
                f"Found {count} similar BRDs. Review their structure for consistency."
            )

        # Check for scope patterns
        if context.get("scope_boundaries", {}).get("in_scope"):
            recommendations.append(
                f"Scope boundaries available. Reference {len(context['scope_boundaries']['in_scope'])} "
                "in-scope items from similar projects."
            )

        # Check for terminology
        if context.get("terminology"):
            categories = len(context["terminology"])
            recommendations.append(
                f"Organizational terminology available for {categories} categories. "
                "Use consistent terminology in this BRD."
            )

        return recommendations


# Singleton
_historian = None


def get_brd_historian() -> BRDHistorian:
    """Get or create BRDHistorian singleton"""
    global _historian
    if _historian is None:
        _historian = BRDHistorian()
    return _historian
