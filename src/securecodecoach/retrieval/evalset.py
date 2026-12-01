"""Load eval/retrieval_set.jsonl and score retrieved chunks with Hit@k and MRR."""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Expect:
    doc: str
    page: int | None = None


@dataclass(frozen=True)
class EvalCase:
    q: str
    expect: list[Expect]

    @property
    def answerable(self) -> bool:
        return len(self.expect) > 0


def load_cases(path: Path) -> list[EvalCase]:
    cases: list[EvalCase] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw or "TODO" in raw:
            continue
        item = json.loads(raw)
        expects = [
            Expect(doc=str(e["doc"]).lower(), page=e.get("page")) for e in item.get("expect", [])
        ]
        cases.append(EvalCase(q=item["q"], expect=expects))
    return cases


def matches(expect: Expect, row: dict) -> bool:
    haystack = " ".join(str(row.get(k) or "") for k in ("document", "url", "path")).lower()
    if expect.doc not in haystack:
        return False
    if expect.page is None:
        return True
    start = row.get("page_no")
    end = row.get("page_end") or start
    if start is None:
        return False
    return int(start) <= expect.page <= int(end)


def first_hit(case: EvalCase, results: list[dict]) -> int:
    """1-based rank of the first matching chunk in `results`, or 0 if none matched."""
    for rank, row in enumerate(results, start=1):
        if any(matches(exp, row) for exp in case.expect):
            return rank
    return 0


def summarise(ranks: list[int], k: int = 5) -> dict[str, float]:
    """Compute Hit@k and Mean Reciprocal Rank over answerable questions."""
    if not ranks:
        return {"hit": 0.0, "mrr": 0.0}
    hits = sum(1 for r in ranks if 0 < r <= k)
    mrr = sum(1.0 / r for r in ranks if r > 0) / len(ranks)
    return {"hit": hits / len(ranks), "mrr": mrr}
