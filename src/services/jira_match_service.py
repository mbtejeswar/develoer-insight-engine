from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from agent.llm import get_llm
from jira_integration.client import get_jira_client
from retrieval.jira_match_store import get_jira_match_store
from retrieval.feedback_reranker import get_feedback_manager
from utils.logger import get_logger

logger = get_logger(__name__)

FETCH_K_MULTIPLIER = 3
DEFAULT_TOP_K = 5
DEFAULT_SUMMARIZE = True


@dataclass
class JiraMatchResult:
    issue_key: str
    summary: str
    similarity_score: float
    status: str = ""
    resolution_text: str = ""
    solution_summary: str = ""
    priority: str = ""
    components: str = ""
    labels: str = ""
    created_date: str = ""
    resolution_date: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "issue_key": self.issue_key,
            "summary": self.summary,
            "similarity_score": round(self.similarity_score, 3),
            "status": self.status,
            "resolution_text": self.resolution_text,
            "solution_summary": self.solution_summary,
            "priority": self.priority,
            "components": self.components,
            "labels": self.labels,
            "created_date": self.created_date,
            "resolution_date": self.resolution_date,
        }


class JiraMatchService:
    def __init__(
        self,
        top_k: int = DEFAULT_TOP_K,
        summarize: bool = DEFAULT_SUMMARIZE,
    ) -> None:
        self.top_k = top_k
        self.summarize = summarize
        self.store = get_jira_match_store()
        self.feedback = get_feedback_manager()
        self.jira_client = get_jira_client()
        self._llm = get_llm() if summarize else None
        logger.info(
            f"JiraMatchService initialised — "
            f"store has {self.store.count_resolved()} resolved tickets, "
            f"top_k={top_k}, summarize={summarize}"
        )

    def find_similar(
        self,
        issue_key: Optional[str] = None,
        query_text: Optional[str] = None,
        top_k: Optional[int] = None,
        summarize: Optional[bool] = None,
    ) -> Dict[str, Any]:
        k = top_k or self.top_k
        do_summarize = summarize if summarize is not None else self.summarize

        resolved_query_text = query_text or ""
        resolved_issue_key = issue_key or ""

        if issue_key:
            try:
                issue_data = self.jira_client.get_issue(issue_key)
                fields = issue_data.get("fields", {})
                resolved_query_text = self._build_query_text(fields)
                logger.info(f"[JiraMatch] Built query from {issue_key}: {resolved_query_text[:80]}...")
            except Exception as exc:
                logger.warning(f"[JiraMatch] Could not fetch {issue_key}, using issue_key as query: {exc}")
                resolved_query_text = issue_key

        if not resolved_query_text.strip():
            return {
                "query_issue_key": resolved_issue_key,
                "query_text": resolved_query_text,
                "total_found": 0,
                "results": [],
                "pattern_summary": "",
                "error": "No query text provided or could not fetch ticket",
            }

        if self.store.count_resolved() == 0:
            logger.warning("[JiraMatch] Knowledge base is empty — run ingest_historical_data.py first")
            return {
                "query_issue_key": resolved_issue_key,
                "query_text": resolved_query_text,
                "total_found": 0,
                "results": [],
                "pattern_summary": "",
                "error": "Knowledge base is empty. Run: python scripts/ingest_historical_data.py",
            }

        candidates = self.store.retrieve(
            resolved_query_text,
            top_k=k * FETCH_K_MULTIPLIER,
        )
        candidates = [c for c in candidates if c["issue_key"] != resolved_issue_key]

        if not candidates:
            return {
                "query_issue_key": resolved_issue_key,
                "query_text": resolved_query_text,
                "total_found": 0,
                "results": [],
                "pattern_summary": "",
            }

        ranked = self.feedback.rerank(candidates)[:k]

        results: List[JiraMatchResult] = []
        for candidate in ranked:
            meta = candidate.get("metadata", {})
            result = JiraMatchResult(
                issue_key=candidate["issue_key"],
                summary=meta.get("summary", candidate.get("text", "")[:100]),
                similarity_score=candidate.get("reranked_score", candidate.get("rrf_score", 0.0)),
                status=meta.get("status", ""),
                resolution_text=meta.get("resolution_text", ""),
                priority=meta.get("priority", ""),
                components=meta.get("components", ""),
                labels=meta.get("labels", ""),
                created_date=meta.get("created_date", ""),
                resolution_date=meta.get("resolution_date", ""),
            )
            results.append(result)

        if do_summarize and self._llm and results:
            self._add_solution_summaries(results, resolved_query_text)

        pattern_summary = ""
        if do_summarize and self._llm and len(results) >= 2:
            pattern_summary = self._generate_pattern_summary(
                results, resolved_query_text
            )

        logger.info(
            f"[JiraMatch] Found {len(results)} similar tickets "
            f"for query '{resolved_query_text[:50]}'"
        )

        return {
            "query_issue_key": resolved_issue_key,
            "query_text": resolved_query_text[:200],
            "total_found": len(results),
            "results": [r.to_dict() for r in results],
            "pattern_summary": pattern_summary,
        }

    def index_resolved_ticket(
        self,
        issue_key: str,
        fields: Dict[str, Any],
        resolution_text: str = "",
        resolution_date: str = "",
        comments_text: str = "",
    ) -> None:
        query_text = self._build_query_text(fields)
        if not query_text.strip():
            logger.warning(f"[JiraMatch] Skipping {issue_key} — empty text")
            return

        solution_parts = [resolution_text, comments_text]
        solution_text = " ".join(p for p in solution_parts if p).strip()

        status_obj = fields.get("status", {})
        priority_obj = fields.get("priority") or {}
        components = fields.get("components", [])

        metadata = {
            "summary": fields.get("summary", "")[:500],
            "status": status_obj.get("name", "") if isinstance(status_obj, dict) else "",
            "priority": priority_obj.get("name", "") if isinstance(priority_obj, dict) else "",
            "labels": ", ".join(str(l) for l in fields.get("labels", [])),
            "components": ", ".join(
                c.get("name", "") for c in components if isinstance(c, dict)
            ),
            "resolution_text": solution_text[:1000],
            "created_date": str(fields.get("created", "")),
            "resolution_date": resolution_date,
            "is_resolved": "true",
        }

        self.store.upsert_resolved(issue_key, query_text, metadata)
        logger.info(f"[JiraMatch] Indexed resolved ticket {issue_key}")

    def _build_query_text(self, fields: Dict[str, Any]) -> str:
        parts = [
            fields.get("summary", ""),
            fields.get("description") or "",
            " ".join(str(l) for l in fields.get("labels", [])),
            " ".join(
                c.get("name", "")
                for c in fields.get("components", [])
                if isinstance(c, dict)
            ),
        ]
        return " ".join(p for p in parts if p).strip()

    def _add_solution_summaries(
        self,
        results: List[JiraMatchResult],
        query_text: str,
    ) -> None:
        for result in results:
            if not result.resolution_text:
                result.solution_summary = "No resolution details available."
                continue
            try:
                prompt = (
                    f"A developer is working on: '{query_text[:300]}'\n\n"
                    f"A similar past ticket '{result.issue_key}' was: '{result.summary}'\n\n"
                    f"How it was resolved: '{result.resolution_text[:600]}'\n\n"
                    f"In 2-3 sentences, summarize how this past ticket was solved "
                    f"and why it is relevant to the developer's current task. "
                    f"Be specific and actionable. Do not repeat the ticket key."
                )
                result.solution_summary = self._llm.invoke(
                    prompt=prompt,
                    max_tokens=150,
                    temperature=0.3,
                )
            except Exception as exc:
                logger.warning(f"[JiraMatch] Summary failed for {result.issue_key}: {exc}")
                result.solution_summary = result.resolution_text[:200]

    def _generate_pattern_summary(
        self,
        results: List[JiraMatchResult],
        query_text: str,
    ) -> str:
        try:
            tickets_summary = "\n".join(
                f"- {r.issue_key}: {r.summary} | Resolution: {r.resolution_text[:150]}"
                for r in results[:5]
                if r.resolution_text
            )
            if not tickets_summary:
                return ""

            prompt = (
                f"A developer is working on: '{query_text[:300]}'\n\n"
                f"These are the most similar past resolved tickets:\n{tickets_summary}\n\n"
                f"In 3-4 sentences, identify the common pattern or approach used to resolve "
                f"these similar issues. What should the developer keep in mind based on "
                f"this historical evidence? Be direct and practical."
            )
            return self._llm.invoke(
                prompt=prompt,
                max_tokens=200,
                temperature=0.3,
            )
        except Exception as exc:
            logger.warning(f"[JiraMatch] Pattern summary failed: {exc}")
            return ""


_jira_match_service: Optional[JiraMatchService] = None


def get_jira_match_service() -> JiraMatchService:
    global _jira_match_service
    if _jira_match_service is None:
        _jira_match_service = JiraMatchService()
    return _jira_match_service
