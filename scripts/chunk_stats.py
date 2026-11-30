"""Measure chunk strategies and inspect random spot checks."""

import argparse
import asyncio
import re
import sys
from pathlib import Path

from securecodecoach.config import Settings
from securecodecoach.db.chunks import BUCKETS, ChunkRepository
from securecodecoach.db.session import AsyncSessionLocal, engine

NOTES = Path("NOTES.md")
START_MARKER = "<!-- chunks:start -->"
END_MARKER = "<!-- chunks:end -->"


def format_table(stats_list: list[dict]) -> str:
    headers = [
        "Strategy",
        "Docs",
        "Chunks",
        "Parents",
        "Tokens",
        "Min",
        "P10",
        "Median",
        "P90",
        "Max",
        "Tiny(<20)",
        "Over",
        "Dupes",
        "Biggest doc",
    ]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for s in stats_list:
        row = [
            s["strategy"],
            str(s["documents"]),
            str(s["chunks"]),
            str(s["parents"]),
            str(s["tokens"]),
            str(s["min"]),
            str(s["p10"]),
            str(s["median"]),
            str(s["p90"]),
            str(s["max"]),
            str(s["tiny"]),
            str(s["over"]),
            str(s["duplicates"]),
            s["biggest"],
        ]
        lines.append("| " + " | ".join(row) + " |")

    lines.append("\n**Token size histogram:**\n")
    edges = [*BUCKETS, "inf"]
    bucket_labels = [f"{a}-{b}" for a, b in zip(BUCKETS, edges[1:], strict=False)]
    lines.append("| Strategy | " + " | ".join(bucket_labels) + " |")
    lines.append("| --- | " + " | ".join("---" for _ in bucket_labels) + " |")
    for s in stats_list:
        lines.append(f"| {s['strategy']} | " + " | ".join(str(x) for x in s["histogram"]) + " |")
    return "\n".join(lines)


def write_notes(markdown: str) -> None:
    block = f"{START_MARKER}\n{markdown}\n{END_MARKER}"
    if NOTES.exists():
        content = NOTES.read_text(encoding="utf-8")
        if START_MARKER in content and END_MARKER in content:
            content = re.sub(
                f"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}",
                block,
                content,
                flags=re.DOTALL,
            )
        else:
            content = content.rstrip() + "\n\n## Chunks measurement\n\n" + block + "\n"
    else:
        content = "## Chunks measurement\n\n" + block + "\n"
    NOTES.write_text(content, encoding="utf-8")


async def run(args: argparse.Namespace) -> int:
    async with AsyncSessionLocal() as session:
        repo = ChunkRepository(session)
        if args.spot > 0:
            samples = await repo.sample(args.strategy, args.spot, args.seed)
            for idx, item in enumerate(samples, start=1):
                path = " > ".join(item["headings"]) or "(no heading)"
                doc, page = item["document"], item["page"]
                print(f"\n--- Spot #{idx} [id={item['id']}] {doc} (page {page}) ---")
                print(f"Kind: {item['kind']} | Tokens: {item['tokens']} | Section: {path}")
                print(item["text"])
            await engine.dispose()
            return 0

        stats_list = []
        for strat in ("structure", "fixed"):
            st = await repo.stats(strat, args.tokens)
            if st["chunks"] > 0:
                stats_list.append(st)

    await engine.dispose()
    if not stats_list:
        print("No chunks found. Run scripts/chunk_corpus.py first.")
        return 1

    table_md = format_table(stats_list)
    print(table_md)
    write_notes(table_md)
    print("\nWritten to NOTES.md between the chunks markers.")
    return 0


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    cfg = Settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strategy", default="structure", choices=["fixed", "structure"])
    parser.add_argument("--spot", type=int, default=0, help="print N sample chunks")
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--tokens", type=int, default=cfg.chunk_tokens)
    return asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
