"""ChunkRepository against a real Postgres: replace, parents, metadata refresh, stats & sample."""

import pytest
from sqlalchemy import select

from securecodecoach.config import Settings
from securecodecoach.db.chunks import ChunkRepository
from securecodecoach.db.models import Chunk, Document, Page
from securecodecoach.db.session import make_engine, make_sessionmaker
from securecodecoach.ingest.chunk import chunk_pages


@pytest.fixture
async def repo_session(database_url):
    settings = Settings(app_env="ci", database_url=database_url, _env_file=None)
    engine = make_engine(settings)
    sessionmaker = make_sessionmaker(engine)
    async with sessionmaker() as session:
        await session.execute(Chunk.__table__.delete())
        await session.execute(Document.__table__.delete())
        await session.commit()
        doc = Document(
            external_id="doc-chunk-test",
            title="OWASP Argon2 Guide",
            doc_type="html",
            sha256="a" * 64,
            metadata_={"topic": "auth", "parser": "bs4", "chars": 1200},
        )
        session.add(doc)
        await session.flush()
        p1 = "Argon2id is the recommended password hashing algorithm. " * 25
        p2 = "Configure memory size to at least 19 MiB with 2 iterations. " * 25
        session.add(
            Page(
                document_id=doc.id,
                page_no=1,
                text=f"## Password Storage\n\n{p1}\n\n{p2}",
                headings=["OWASP"],
            )
        )
        await session.commit()
        yield session, doc
    await engine.dispose()


async def test_replace_stores_parents_and_copies_filtered_metadata(repo_session):
    session, doc = repo_session
    repo = ChunkRepository(session)
    pages = await repo.pages(doc.id)
    pieces = chunk_pages(pages, "structure", max_tokens=120)
    stored = await repo.replace(doc, "structure", pieces)
    assert stored >= 2
    assert await repo.exists(doc.id, "structure") is True

    rows = (await session.scalars(select(Chunk).where(Chunk.document_id == doc.id))).all()
    parents = [r for r in rows if r.kind == "parent"]
    children = [r for r in rows if r.kind != "parent"]
    assert len(parents) == 1
    assert all(c.parent_id == parents[0].id for c in children)
    assert children[0].metadata_ == {"topic": "auth", "doc_type": "html"}


async def test_replace_is_idempotent(repo_session):
    session, doc = repo_session
    repo = ChunkRepository(session)
    pieces = chunk_pages(await repo.pages(doc.id), "fixed", max_tokens=150, overlap=20)
    first = await repo.replace(doc, "fixed", pieces)
    second = await repo.replace(doc, "fixed", pieces)
    assert first == second
    assert len(await repo.todo("fixed")) == 0
    assert len(await repo.todo("fixed", rebuild=True)) == 1


async def test_refresh_metadata_updates_existing_chunks(repo_session):
    session, doc = repo_session
    repo = ChunkRepository(session)
    pieces = chunk_pages(await repo.pages(doc.id), "structure", max_tokens=200)
    await repo.replace(doc, "structure", pieces)

    doc.metadata_ = {"topic": "cryptography", "level": "L2", "extract": {"prompt": "v1"}}
    await repo.refresh_metadata(doc)
    chunk = await session.scalar(select(Chunk).where(Chunk.document_id == doc.id))
    assert chunk.metadata_ == {"topic": "cryptography", "level": "L2", "doc_type": "html"}


async def test_stats_and_deterministic_sample(repo_session):
    session, doc = repo_session
    repo = ChunkRepository(session)
    pieces = chunk_pages(await repo.pages(doc.id), "structure", max_tokens=120)
    await repo.replace(doc, "structure", pieces)

    st = await repo.stats("structure", limit_tokens=120)
    assert st["documents"] == 1
    assert st["chunks"] >= 2
    assert st["parents"] == 1
    assert sum(st["histogram"]) == st["chunks"]

    s1 = await repo.sample("structure", count=2, seed=11)
    s2 = await repo.sample("structure", count=2, seed=11)
    assert [x["id"] for x in s1] == [x["id"] for x in s2]
