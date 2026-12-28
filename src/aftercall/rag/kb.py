"""Retrieval over approved content only. Answers must cite a source ID; otherwise refuse and offer a human."""

import json
import math
import re
from collections import Counter
from datetime import date
from pathlib import Path

from pydantic import BaseModel

KB_PATH = Path(__file__).resolve().parents[3] / "knowledge" / "approved.json"
_STOP = set("a an the to of and or is are i my you your it in on for do can be at with this that what how "
            "will if me when should does did".split())


class KnowledgeDoc(BaseModel):
    source_id: str
    title: str
    owner: str
    version: str
    review_date: date
    approved: bool
    clinical: bool
    text: str


class Answer(BaseModel):
    text: str
    source_id: str | None  # None means refusal
    clinical: bool = False

    @property
    def refused(self) -> bool:
        return self.source_id is None


REFUSAL = ("I'm sorry, I can't answer that from the information I've been given. "
           "I can arrange for a member of the team to call you back. Would you like that?")


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z]+", text.lower()) if t not in _STOP]


class KnowledgeBase:
    """shortcut: in-memory TF-IDF; move to pgvector embeddings (ADR-004) when content exceeds a few hundred items."""

    def __init__(self, docs: list[KnowledgeDoc], today: date, min_score: float = 0.3) -> None:
        self.docs = [d for d in docs if d.approved and d.review_date >= today]
        self.min_score = min_score
        df: Counter[str] = Counter(t for d in self.docs for t in set(_tokens(d.title + " " + d.text)))
        self.idf = {t: math.log((1 + len(self.docs)) / (1 + n)) + 1 for t, n in df.items()}
        self.vecs = [self._vec(d.title + " " + d.text) for d in self.docs]

    @classmethod
    def load(cls, today: date, path: Path = KB_PATH) -> "KnowledgeBase":
        return cls([KnowledgeDoc.model_validate(d) for d in json.loads(path.read_text())], today)

    def _vec(self, text: str) -> dict[str, float]:
        tf = Counter(_tokens(text))
        v = {t: c * self.idf.get(t, 0.0) for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def retrieve(self, query: str) -> tuple[KnowledgeDoc | None, float]:
        q = self._vec(query)
        scored = [(sum(q.get(t, 0) * w for t, w in v.items()), d) for v, d in zip(self.vecs, self.docs, strict=True)]
        score, doc = max(scored, key=lambda x: x[0], default=(0.0, None))
        return (doc, score) if doc and score >= self.min_score else (None, score)

    def answer(self, query: str) -> Answer:
        doc, _ = self.retrieve(query)
        if doc is None:
            return Answer(text=REFUSAL, source_id=None)
        # Verbatim approved text only: the agent never paraphrases clinical content.
        # The source goes in the call record for staff, not in the text, which is read aloud.
        return Answer(text=doc.text, source_id=f"{doc.source_id} v{doc.version}", clinical=doc.clinical)
