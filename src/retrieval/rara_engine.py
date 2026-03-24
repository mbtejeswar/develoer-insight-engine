from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from retrieval.ticket_store import get_ticket_store
from retrieval.feedback_reranker import get_feedback_manager

logger = logging.getLogger(__name__)

MIN_RRF_SCORE: float = 0.005
MAX_EVIDENCE_TICKETS: int = 3
MAX_EVIDENCE_TEXT_LEN: int = 400


class RARAEngine:
    def __init__(
        self,
        top_k: int = MAX_EVIDENCE_TICKETS,
        min_rrf_score: float = MIN_RRF_SCORE,
    ) -> None:
        self.top_k = top_k
        self.min_rrf_score = min_rrf_score
        self.store = get_ticket_store()
        self.feedback = get_feedback_manager()
        logger.info(
            f"RARAEngine initialised — store has {self.store.count()} tickets, "
            f"top_k={top_k}, min_rrf={min_rrf_score}"
        )

    def build_augmented_prompt(
        self,
        issue_key: str,
        ticket_text: str,
        base_analysis_prompt: str,
    ) -> str:
        if self.store.count() == 0:
            logger.info(f"[RARA] No historical tickets — using base prompt for {issue_key}.")
            return base_analysis_prompt

        candidates = self.store.retrieve(ticket_text, top_k=self.top_k * 2)
        candidates = [c for c in candidates if c["issue_key"] != issue_key]

        if not candidates:
            return base_analysis_prompt

        ranked = self.feedback.rerank(candidates)

        evidence_tickets = [
            c for c in ranked
            if c["rrf_score"] >= self.min_rrf_score
        ][: self.top_k]

        if not evidence_tickets:
            logger.info(f"[RARA] All candidates below min_rrf threshold for {issue_key}.")
            return base_analysis_prompt

        evidence_block = self._format_evidence_block(evidence_tickets)
        augmented = f"{evidence_block}\n\n---\n\n{base_analysis_prompt}"

        logger.info(
            f"[RARA] Augmented prompt with {len(evidence_tickets)} evidence "
            f"tickets for {issue_key}."
        )
        return augmented

    def index_ticket(
        self,
        issue_key: str,
        ticket_text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.store.upsert(
            issue_key=issue_key,
            text=ticket_text,
            metadata=metadata or {},
        )
        logger.info(f"[RARA] Indexed ticket {issue_key} into hybrid store.")

    def get_evidence_for_ticket(
        self,
        ticket_text: str,
        ticket: dict = None,
        issue_key: Optional[str] = None,
        use_decomposition: bool = False,
        use_type_awareness: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve evidence for a ticket, with optional query decomposition and type awareness.

        Args:
            ticket_text: Full ticket text
            ticket: Full ticket dict (needed for decomposition and type awareness)
            issue_key: Issue key to exclude from results
            use_decomposition: Whether to use query decomposition
            use_type_awareness: Whether to use type-aware retrieval

        Returns:
            List of evidence dictionaries
        """
        # Get ticket type for type-aware retrieval
        query_type = None
        if use_type_awareness and ticket:
            query_type = ticket.get('issuetype', ticket.get('issue_type', None))

        if use_decomposition and ticket:
            # Decompose query
            sub_queries = self.decompose_query(ticket)

            all_candidates = []

            # Retrieve for each sub-query
            for sq in sub_queries:
                top_k = max(1, int(self.top_k * sq['weight']))

                # Use type-aware retrieval if enabled
                if use_type_awareness and query_type:
                    candidates = self.store.retrieve_by_type(
                        sq['query_text'],
                        query_type=query_type,
                        top_k=top_k
                    )
                else:
                    candidates = self.store.retrieve(
                        sq['query_text'],
                        top_k=top_k
                    )

                # Tag candidates with query type
                for c in candidates:
                    c['query_type'] = sq['query_type']
                    c['query_weight'] = sq['weight']

                all_candidates.extend(candidates)

            # Remove duplicates (by issue key)
            seen_keys = set()
            unique_candidates = []
            for c in all_candidates:
                if c['issue_key'] not in seen_keys:
                    seen_keys.add(c['issue_key'])
                    unique_candidates.append(c)

            candidates = unique_candidates
        else:
            # Original single-query retrieval
            if use_type_awareness and query_type:
                candidates = self.store.retrieve_by_type(
                    ticket_text,
                    query_type=query_type,
                    top_k=self.top_k * 2
                )
            else:
                candidates = self.store.retrieve(ticket_text, top_k=self.top_k * 2)

        # Filter out current ticket
        if issue_key:
            candidates = [c for c in candidates if c["issue_key"] != issue_key]

        # Apply feedback reranking
        return self.feedback.rerank(candidates)[: self.top_k]

    def decompose_query(self, ticket: dict) -> list[dict]:
        """
        Decompose complex ticket into sub-queries for better retrieval.

        Args:
            ticket: Ticket dictionary with summary, description, labels, components

        Returns:
            List of sub-query dictionaries, each with:
            - query_text: The query string
            - query_type: Type of query (main, component, feature, edge_case)
            - weight: Importance weight (0.0-1.0)
        """
        import re

        summary = ticket.get('summary', '')
        description = ticket.get('description', '')
        labels = ticket.get('labels', [])
        components = ticket.get('components', [])

        queries = []

        # Main query (full text)
        queries.append({
            'query_text': f"{summary} {description}",
            'query_type': 'main',
            'weight': 1.0
        })

        # Extract components using NLP patterns
        # Pattern 1: "with X, Y, and Z"
        pattern1 = r'(?:with|and|including|supporting)\s+([A-Z][a-zA-Z\s]+)(?:,|\s+and\s+|\s+and\s+)'
        matches = re.findall(pattern1, description, re.IGNORECASE)
        for match in matches[:2]:  # Limit to 2 matches
            component_name = match.strip()
            if len(component_name.split()) >= 2:  # At least 2 words
                queries.append({
                    'query_text': f"{summary} {component_name}",
                    'query_type': 'component',
                    'weight': 0.8
                })

        # Pattern 2: Commas in summary
        if ',' in summary:
            parts = [p.strip() for p in summary.split(',')]
            if len(parts) > 1:
                for part in parts[1:3]:  # First 2 parts after main topic
                    if len(part.split()) >= 2:  # At least 2 words
                        queries.append({
                            'query_text': f"{summary.split(',')[0].strip()} {part}",
                            'query_type': 'component',
                            'weight': 0.7
                        })

        # Pattern 3: Label-based queries
        for label in labels[:3]:  # Limit to 3 labels
            if label.lower() not in ['enhancement', 'bug', 'task']:
                queries.append({
                    'query_text': f"{label} {summary}",
                    'query_type': 'feature',
                    'weight': 0.6
                })

        # Pattern 4: Component-based queries
        for component in (components or [])[:2]:  # Limit to 2 components
            comp_name = component if isinstance(component, str) else component.get('name', '')
            if comp_name:
                queries.append({
                    'query_text': f"{comp_name} {summary}",
                    'query_type': 'component',
                    'weight': 0.7
                })

        # Pattern 5: Edge case queries
        edge_case_keywords = ['edge case', 'error handling', 'exception', 'failure', 'timeout', 'retry']
        text_lower = f"{summary} {description}".lower()
        for keyword in edge_case_keywords:
            if keyword in text_lower:
                queries.append({
                    'query_text': f"{keyword} {summary}",
                    'query_type': 'edge_case',
                    'weight': 0.5
                })
                break  # Only add first edge case match

        # Deduplicate queries
        seen = set()
        unique_queries = []
        for q in queries:
            query_key = (q['query_text'][:50].lower(), q['query_type'])
            if query_key not in seen:
                seen.add(query_key)
                unique_queries.append(q)

        # Limit to max 5 sub-queries
        result = unique_queries[:5]

        if len(result) > 1:
            logger.info(f"Decomposed ticket into {len(result)} sub-queries")
            for q in result[1:]:  # Skip main query in log
                logger.debug(f"  Sub-query: {q['query_type']} (weight={q['weight']})")

        return result

    def compress_evidence(
        self,
        evidence: List[Dict[str, Any]],
        max_tokens_per_doc: int = 150
    ) -> List[Dict[str, Any]]:
        """
        Compress evidence documents to key points only.

        Args:
            evidence: List of evidence documents
            max_tokens_per_doc: Target token count per document

        Returns:
            List of compressed evidence documents
        """
        compressed = []

        for ev in evidence:
            original_text = ev.get('text', '')

            # Extract key resolution points
            summary = self._extract_resolution(original_text)

            # Create compressed version
            compressed.append({
                'issue_key': ev['issue_key'],
                'rrf_score': ev.get('rrf_score', ev.get('reranked_score', 0)),
                'summary': ev.get('summary', ''),
                'compressed_text': summary,
                'original_length': len(original_text),
                'compressed_length': len(summary)
            })

        # Log compression statistics
        if compressed:
            total_original = sum(e['original_length'] for e in compressed)
            total_compressed = sum(e['compressed_length'] for e in compressed)
            compression_ratio = (1 - total_compressed / total_original) * 100 if total_original > 0 else 0

            logger.info(
                f"Context compression: {total_original} → {total_compressed} chars "
                f"({compression_ratio:.1f}% reduction)"
            )

        return compressed

    def _extract_resolution(self, text: str) -> str:
        """
        Extract resolution/summary from ticket text.

        Strategies (tried in order):
        1. Look for "Resolution:" section
        2. Look for last comment (usually resolution)
        3. Extract first and last sentence
        4. Truncate to max length

        Args:
            text: Full ticket text

        Returns:
            Compressed/extracted text
        """
        import re

        # Strategy 1: Look for resolution section
        resolution_match = re.search(
            r'(?:Resolution|Solution|Fix|Result):?\s*\n+(.*?)(?:\n\n|\Z)',
            text,
            re.IGNORECASE
        )
        if resolution_match:
            resolution = resolution_match.group(1).strip()
            if len(resolution) > 20:  # Only use if substantial
                return resolution[:300]

        # Strategy 2: Extract last meaningful paragraph
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
        if paragraphs:
            last_para = paragraphs[-1]
            if len(last_para) > 50 and any(word in last_para.lower() for word in ['resolv', 'fix', 'implement', 'complet']):
                return last_para[:300]

        # Strategy 3: First sentence (summary) + last sentence
        sentences = [s.strip() for s in text.split('.') if s.strip()]
        if len(sentences) >= 2:
            first = sentences[0]
            last = sentences[-1]
            combined = f"{first}. [..] {last}."
            if len(combined) <= 350:
                return combined

        # Strategy 4: Truncate with smart cutoff
        if len(text) > 350:
            # Try to find a sentence break near 300 chars
            truncated = text[:300]
            last_period = truncated.rfind('.')
            if last_period > 150:
                return text[:last_period + 1]
            return truncated + "..."

        return text

    def _format_evidence_block(
        self, evidence_tickets: List[Dict[str, Any]]
    ) -> str:
        lines = []

        for rank, ticket in enumerate(evidence_tickets, start=1):
            meta = ticket.get("metadata", {})
            sim_pct = round(ticket.get("reranked_score", ticket.get("rrf_score", 0)) * 100, 1)

            # Use compressed text if available, otherwise fall back to summary or text
            if 'compressed_text' in ticket:
                description = ticket['compressed_text']
            else:
                description = meta.get("summary", ticket.get("text", "")[:100])

            lines.append(
                f"{rank}. **{ticket['issue_key']}** — {description} "
                f"({sim_pct}% similar)\n"
            )

        return "\n".join(lines)

    def get_evidence_with_clustering(
        self,
        ticket: dict,
        issue_key: str,
        use_clustering: bool = True,
        top_k_cluster: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Retrieve evidence using clustering for better relevance.

        Args:
            ticket: Ticket dict
            issue_key: Issue key
            use_clustering: Whether to use clustering
            top_k_cluster: Number of cluster members to include

        Returns:
            List of evidence tickets with clustering applied
        """
        if not use_clustering:
            return self.get_evidence_for_ticket(
                ticket_text=f"{ticket.get('summary')} {ticket.get('description')}",
                ticket=ticket,
                issue_key=issue_key
            )

        try:
            from graph.requirement_graph import get_requirement_graph
            from graph.clustering import RequirementClusterer

            # Get graph and clusterer
            graph = get_requirement_graph()
            if graph.node_count() < 5:
                logger.info("Not enough nodes for clustering, using regular retrieval")
                return self.get_evidence_for_ticket(
                    ticket_text=f"{ticket.get('summary')} {ticket.get('description')}",
                    ticket=ticket,
                    issue_key=issue_key
                )

            clusterer = RequirementClusterer(graph)

            # Detect communities
            partition = clusterer.detect_communities(resolution=1.0)

            if not partition:
                logger.info("Clustering failed, using regular retrieval")
                return self.get_evidence_for_ticket(
                    ticket_text=f"{ticket.get('summary')} {ticket.get('description')}",
                    ticket=ticket,
                    issue_key=issue_key
                )

            # Get cluster evidence
            cluster_evidence = clusterer.get_cluster_evidence(
                issue_key,
                partition,
                top_k=top_k_cluster
            )

            # Get cluster keywords for context
            keywords = clusterer.get_cluster_keywords(partition, top_n=3)

            if keywords:
                cluster_id = partition.get(issue_key)
                if cluster_id in keywords:
                    logger.info(
                        f"Cluster #{cluster_id} keywords for {issue_key}: "
                        f"{', '.join(keywords[cluster_id])}"
                    )

            # Get regular evidence
            regular_evidence = self.get_evidence_for_ticket(
                ticket_text=f"{ticket.get('summary')} {ticket.get('description')}",
                ticket=ticket,
                issue_key=issue_key
            )

            # Merge and deduplicate
            all_evidence = regular_evidence + cluster_evidence
            seen = set()
            unique_evidence = []
            for e in all_evidence:
                if e['issue_key'] not in seen:
                    seen.add(e['issue_key'])
                    unique_evidence.append(e)

            return unique_evidence[:self.top_k]

        except ImportError as e:
            logger.warning(f"Clustering dependencies not available: {e}")
            return self.get_evidence_for_ticket(
                ticket_text=f"{ticket.get('summary')} {ticket.get('description')}",
                ticket=ticket,
                issue_key=issue_key
            )
        except Exception as e:
            logger.error(f"Clustering failed: {e}")
            return self.get_evidence_for_ticket(
                ticket_text=f"{ticket.get('summary')} {ticket.get('description')}",
                ticket=ticket,
                issue_key=issue_key
            )


_rara_engine: Optional[RARAEngine] = None


def get_rara_engine() -> RARAEngine:
    global _rara_engine
    if _rara_engine is None:
        _rara_engine = RARAEngine()
    return _rara_engine
