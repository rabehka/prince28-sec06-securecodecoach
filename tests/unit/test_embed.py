import math

import httpx
import pytest

from securecodecoach.config import Settings
from securecodecoach.ingest.embed import (
    ApiEmbedder,
    EmbeddingError,
    FakeEmbedder,
    TokenPace,
    build_embedder,
    cosine,
    fit,
)


def test_fit_truncates_and_normalizes():
    vec = fit([3.0, 4.0, 99.0], 2)
    assert len(vec) == 2
    assert math.isclose(vec[0], 0.6)
    assert math.isclose(vec[1], 0.8)
    assert math.isclose(cosine(vec, vec), 1.0)


def test_fit_raises_when_vector_too_short():
    with pytest.raises(EmbeddingError, match="returned 2 numbers"):
        fit([1.0, 2.0], 4)


def test_fake_embedder_similarity():
    embedder = FakeEmbedder(dims=64)
    v1 = embedder.one("argon2id password hashing")
    v2 = embedder.one("password hashing argon2id")
    v3 = embedder.one("kubernetes network policy")
    assert math.isclose(cosine(v1, v2), 1.0)
    assert cosine(v1, v3) < 0.5


def test_build_embedder_none_without_key():
    settings = Settings(gemini_api_key="", embed_api_key="")
    assert build_embedder(settings) is None


def test_build_embedder_uses_gemini_key_fallback():
    settings = Settings(gemini_api_key="gem-key", embed_api_key="")
    embedder = build_embedder(settings)
    assert isinstance(embedder, ApiEmbedder)
    assert embedder.model == settings.embed_model


async def test_api_embedder_batches_and_sorts_by_index():
    seen_bodies = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.content)
        seen_bodies.append(body)
        data = [
            {"index": i, "embedding": [float(i + 1), 0.0, 0.0, 0.0]}
            for i in reversed(range(len(body["input"])))
        ]
        return httpx.Response(200, json={"data": data})

    client = httpx.AsyncClient(
        base_url="https://example.test", transport=httpx.MockTransport(handler)
    )
    embedder = ApiEmbedder("https://example.test", "k", "m", 2, batch=2, client=client)
    vectors = await embedder.embed(["a", "b", "c"])
    assert len(seen_bodies) == 2
    assert len(vectors) == 3
    assert vectors[0] == [1.0, 0.0]


async def test_api_embedder_templates_gemini_2():
    captured = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        captured.extend(json.loads(request.content)["input"])
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0, 0.0]}]})

    client = httpx.AsyncClient(
        base_url="https://example.test", transport=httpx.MockTransport(handler)
    )
    embedder = ApiEmbedder("https://example.test", "k", "gemini-embedding-2", 2, client=client)
    await embedder.embed(["doc text"], query=False)
    await embedder.embed(["query text"], query=True)
    assert captured[0] == "title: none | text: doc text"
    assert captured[1] == "task: search result | query: query text"


async def test_api_embedder_retries_429_with_retry_after():
    attempts = 0
    slept = []

    async def fake_sleep(sec: float) -> None:
        slept.append(sec)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"retry-after": "3"}, text="rate limited")
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0, 0.0]}]})

    client = httpx.AsyncClient(
        base_url="https://example.test", transport=httpx.MockTransport(handler)
    )
    embedder = ApiEmbedder("https://example.test", "k", "m", 2, client=client, sleep=fake_sleep)
    res = await embedder.embed(["hello"])
    assert attempts == 2
    assert slept == [3.0]
    assert len(res) == 1


async def test_api_embedder_stops_immediately_on_401():
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(401, text="bad key")

    client = httpx.AsyncClient(
        base_url="https://example.test", transport=httpx.MockTransport(handler)
    )
    embedder = ApiEmbedder("https://example.test", "k", "m", 2, client=client)
    with pytest.raises(EmbeddingError) as exc:
        await embedder.embed(["hello"])
    assert exc.value.status == 401
    assert attempts == 1


async def test_api_embedder_falls_back_to_single_on_400():
    def handler(request: httpx.Request) -> httpx.Response:
        import json

        inputs = json.loads(request.content)["input"]
        if len(inputs) > 1:
            return httpx.Response(400, text="batch unsupported")
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0, 0.0]}]})

    client = httpx.AsyncClient(
        base_url="https://example.test", transport=httpx.MockTransport(handler)
    )
    embedder = ApiEmbedder("https://example.test", "k", "m", 2, batch=4, client=client)
    res = await embedder.embed(["one", "two"])
    assert embedder.batch == 1
    assert len(res) == 2


async def test_token_pace_waits_when_over_budget():
    now = 0.0
    slept = []

    def clock() -> float:
        return now

    async def sleep(sec: float) -> None:
        nonlocal now
        slept.append(sec)
        now += sec

    pace = TokenPace(600, clock=clock, sleep=sleep)  # 10 tokens/sec
    await pace.wait(10)  # consumes 1s budget -> next at 1.0
    await pace.wait(10)  # must wait 1.0s
    assert math.isclose(slept[-1], 1.0)
