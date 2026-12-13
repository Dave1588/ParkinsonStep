"""Knowledge cards (`knowledge/*.md`) and their TF-IDF retrieval, used by the caregiver agent to cite sources.

Card format: a front-matter block (`id`, `title`, `tags` comma-separated, `medical` yes/no), the body,
then a `## 出處` section whose `- ` list items are the sources.
"""

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

KNOWLEDGE_DIR = Path(__file__).resolve().parents[1] / "knowledge"
_FRONT_MATTER = re.compile(r"\A\ufeff?---\n(.*?)\n---\n(.*)\Z", re.S)
_SOURCES_HEADING = re.compile(r"^## 出處[ \t]*$", re.M)
# See KnowledgeBase.search. Tuned on CAREGIVER_QUESTIONS, then checked on HELD_OUT_QUESTIONS (tests/test_knowledge.py).
RELATIVE_CUTOFF = 0.3


@dataclass(frozen=True)
class Card:
    id: str
    title: str
    tags: tuple[str, ...]
    medical: bool  # answers drawing on this card need the medical disclaimer
    body: str
    sources: tuple[str, ...]
    path: Path

    @property
    def indexed_text(self) -> str:
        """What retrieval sees: title and tags state the topic, so they count twice as much as the body."""
        heading = " ".join([self.title, *self.tags])
        return "\n".join([heading, heading, self.body])


def _parse(path: Path) -> Card:
    match = _FRONT_MATTER.match(path.read_text(encoding="utf-8"))
    if not match:
        raise ValueError(f"{path}: a card must start with a --- front-matter block closed by ---")
    front, rest = match.groups()
    meta = {}
    for line in filter(str.strip, front.splitlines()):
        key, colon, value = line.partition(":")
        if not colon:
            raise ValueError(f"{path}: front-matter line {line!r} is not 'key: value'")
        meta[key.strip()] = value.strip()
    missing = {"id", "title"} - meta.keys()
    if missing:
        raise ValueError(f"{path}: front matter lacks {sorted(missing)}")
    body, *sources = _SOURCES_HEADING.split(rest, maxsplit=1)
    source_lines = sources[0].splitlines() if sources else []
    return Card(id=meta["id"],
                title=meta["title"],
                tags=tuple(t.strip() for t in meta.get("tags", "").split(",") if t.strip()),
                medical=meta.get("medical", "no").lower() == "yes",
                body=body.strip(),
                sources=tuple(line.strip()[2:].strip() for line in source_lines if line.strip().startswith("- ")),
                path=path)


def load_cards(directory: Path) -> list[Card]:
    """All cards in `directory`, in file-name order."""
    return [_parse(p) for p in sorted(Path(directory).glob("*.md"))]


_CJK = r"㐀-鿿豈-﫿"
_TOKEN = re.compile(rf"[{_CJK}]+|[a-z0-9]+(?:-[a-z0-9]+)*")
# Function characters: a bigram containing one (什麼, 他的, 身或) says nothing about a card's topic.
# Characters that also form topic words (會 in 不會, 能 in 功能) stay; only their filler bigrams are listed.
_STOP_CHARS = set("的了是嗎呢吧啊他她我你們這那個什麼怎為很也都就還或和與及在")
_STOP_BIGRAMS = {"時候", "應該", "可以", "真的", "如果", "才能", "會不", "能不", "要不"}


def tokenize(text: str) -> list[str]:
    """Latin words (lower-cased) and Chinese character bigrams without function characters; no segmenter needed."""
    tokens = []
    for run in _TOKEN.findall(text.lower()):
        if re.match(rf"[{_CJK}]", run):
            grams = [run] if len(run) == 1 else [run[i:i + 2] for i in range(len(run) - 1)]
            tokens += [g for g in grams if g not in _STOP_BIGRAMS and not _STOP_CHARS & set(g)]
        else:
            tokens.append(run)
    return tokens


@dataclass(frozen=True)
class Hit:
    card: Card
    score: float  # cosine similarity in (0, 1]


class KnowledgeBase:
    """TF-IDF index over the cards; `search` ranks them by cosine similarity to a question."""

    def __init__(self, cards: list[Card]):
        self.cards = cards
        self._vectorizer = TfidfVectorizer(analyzer=tokenize, sublinear_tf=True)
        if not cards:
            raise ValueError("a knowledge base needs at least one card")
        self._matrix = self._vectorizer.fit_transform(c.indexed_text for c in cards)

    @classmethod
    def from_directory(cls, directory: Path = KNOWLEDGE_DIR) -> "KnowledgeBase":
        return cls(load_cards(directory))

    def search(self, question: str, k: int = 3) -> list[Hit]:
        """Up to `k` cards about the question, best first; empty when no card shares a term with it.

        A card scoring under RELATIVE_CUTOFF of the best card shares only an incidental word with the
        question (e.g. 提示 in a question about metronomes) and is dropped, so it is never cited.
        """
        scores = linear_kernel(self._vectorizer.transform([question]), self._matrix).ravel()  # rows are L2-normalised
        top_k = np.argsort(-scores, kind="stable")[:k]
        min_score = scores.max(initial=0.0) * RELATIVE_CUTOFF
        return [Hit(self.cards[i], float(scores[i])) for i in top_k if scores[i] > 0 and scores[i] >= min_score]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Search the knowledge cards: python -m src.knowledge \"問題\"")
    parser.add_argument("question")
    parser.add_argument("-k", type=int, default=3, help="most cards to show (default 3)")
    args = parser.parse_args(argv)
    hits = KnowledgeBase.from_directory().search(args.question, k=args.k)
    if not hits:
        print("找不到相關的知識卡。")
    for hit in hits:
        print(f"[{hit.score:.3f}] {hit.card.title}（{hit.card.path.name}）")
        for source in hit.card.sources:
            print(f"    - {source}")


if __name__ == "__main__":
    main()
