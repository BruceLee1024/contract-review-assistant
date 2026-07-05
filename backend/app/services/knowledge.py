import re
from typing import Iterable, List

from app.models import KnowledgeCitation, KnowledgeSource


def _tokens(text: str) -> List[str]:
    return [token.lower() for token in re.findall(r"[A-Za-z0-9]+|[\u4e00-\u9fff]{2,}|[\u4e00-\u9fff]", text)]


class HybridKnowledgeIndex:
    """Small local replacement for BM25 + vector + rerank.

    The interface is intentionally narrow so it can be swapped for OpenSearch later.
    """

    def __init__(self, sources: Iterable[KnowledgeSource]):
        self.sources = list(sources)

    def search(self, query: str, contract_type: str, review_stance: str, limit: int = 5) -> List[KnowledgeCitation]:
        query_tokens = set(_tokens(query))
        scored = []
        for source in self.sources:
            if not source.effective:
                continue
            if source.contract_types and contract_type not in source.contract_types:
                continue
            if source.review_stances and review_stance not in source.review_stances:
                continue
            text_tokens = set(_tokens(source.title + " " + source.text))
            overlap = len(query_tokens & text_tokens)
            exact_bonus = 4 if any(part and part in source.text for part in query.split()) else 0
            title_bonus = 3 if any(part and part in source.title for part in query.split()) else 0
            score = overlap + exact_bonus + title_bonus
            if score > 0:
                scored.append((score, source))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            KnowledgeCitation(
                source_id=source.id,
                source_title=source.title,
                category=source.category,
                version=source.version,
                snippet=self._snippet(source.text, query_tokens),
                score=float(score),
            )
            for score, source in scored[:limit]
        ]

    @staticmethod
    def _snippet(text: str, query_tokens: set) -> str:
        sentences = [part.strip() for part in re.split(r"(?<=。)|\n+", text) if part.strip()]
        if not sentences:
            return text[:180]
        best = max(sentences, key=lambda sentence: len(set(_tokens(sentence)) & query_tokens))
        return best[:220]
