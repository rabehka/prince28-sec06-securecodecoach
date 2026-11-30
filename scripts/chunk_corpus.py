"""Cut every parsed document into chunks using the chosen strategy."""

import argparse
import asyncio
import sys
import time

from securecodecoach.config import Settings
from securecodecoach.db.chunks import ChunkRepository
from securecodecoach.db.session import AsyncSessionLocal, engine
from securecodecoach.ingest.chunk import chunk_pages


async def run(args: argparse.Namespace) -> int:
    started = time.perf_counter()
    async with AsyncSessionLocal() as session:
        repo = ChunkRepository(session)
        docs = await repo.todo(args.strategy, rebuild=args.rebuild)
        if not docs:
            print("Nothing to do.")
            await engine.dispose()
            return 0
        total_chunks = 0
        for doc in docs:
            pages = await repo.pages(doc.id)
            pieces = chunk_pages(pages, args.strategy, args.tokens, args.overlap)
            total_chunks += await repo.replace(doc, args.strategy, pieces)
    await engine.dispose()
    took = time.perf_counter() - started
    print(f"{args.strategy}: {len(docs)} document(s) -> {total_chunks} chunk(s) in {took:.1f} s")
    return 0


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    cfg = Settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strategy", default=cfg.chunk_strategy, choices=["fixed", "structure"])
    parser.add_argument("--tokens", type=int, default=cfg.chunk_tokens)
    parser.add_argument("--overlap", type=int, default=cfg.chunk_overlap)
    parser.add_argument("--rebuild", action="store_true", help="re-chunk already chunked documents")
    return asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
