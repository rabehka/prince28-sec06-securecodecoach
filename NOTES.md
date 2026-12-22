## D07 · Parser comparison

<!-- parsers:start -->
| File | Parsers (A / B) | Pages | A found | B found | Time (A / B) | Better, why |
|---|---|---|---|---|---|---|
| Kubernetes_Security_Cheat_Sheet.md | plain (check headings by eye) | 24 | 66,982 chars, 73 headings, 0 tables | - | 0.06 s | Plain Markdown parser cleanly preserved all 73 `#`/`##`/`###` heading breadcrumbs and code fences across 24 ~3,000-char pages without stripping technical syntax. |
| Secrets_Management_Cheat_Sheet.md | plain (check headings by eye) | 22 | 57,376 chars, 69 headings, 0 tables | - | 0.05 s | Extracted all 69 nested section headings cleanly with hierarchical heading paths carried forward onto every continuation page. |
| Session_Management_Cheat_Sheet.md | plain (check headings by eye) | 21 | 57,641 chars, 62 headings, 0 tables | - | 0.04 s | Split cleanly on paragraph boundaries (`~3,000` chars/page) while keeping cookie attribute lists and code blocks intact. |
| secrets-management-cheat-sheet-85cc53ec.md | plain (check headings by eye) | 22 | 57,376 chars, 69 headings, 0 tables | - | 0.03 s | Byte-identical duplicate of `Secrets_Management_Cheat_Sheet.md` (57,376 chars); `parse_corpus.py` deduplicated it via SHA-256 `document_id`. |
| session-management-cheat-sheet-eb8e3021.md | plain (check headings by eye) | 21 | 57,641 chars, 62 headings, 0 tables | - | 0.05 s | Byte-identical duplicate of `Session_Management_Cheat_Sheet.md` (57,641 chars); skipped automatically during ingestion via SHA-256 deduplication. |
| Cross-Site_Request_Forgery_Prevention_Cheat_Shee | plain (check headings by eye) | 20 | 53,283 chars, 39 headings, 0 tables | - | 0.04 s | Preserved all 39 section headings and SameSite / token defense examples across 20 pages in 0.04 s. |
| cross-site-request-forgery-prevention-cheat-shee | plain (check headings by eye) | 20 | 53,283 chars, 39 headings, 0 tables | - | 0.04 s | Byte-identical duplicate of `Cross-Site_Request_Forgery_Prevention_Cheat_Shee` (53,283 chars); deduplicated by content hash. |
| C-Based_Toolchain_Hardening_Cheat_Sheet.md | plain (check headings by eye) | 19 | 51,131 chars, 31 headings, 0 tables | - | 0.04 s | Preserved compiler flag tables and GCC/Clang CLI snippets without mangling hyphens or backticks. |
| XSS_Filter_Evasion_Cheat_Sheet.md | plain (check headings by eye) | 14 | 46,893 chars, 107 headings, 0 tables | - | 0.04 s | Handled 107 granular payload headings and raw HTML/JS evasion strings verbatim without executing or stripping angle brackets. |
| Logging_Vocabulary_Cheat_Sheet.md | plain (check headings by eye) | 14 | 38,773 chars, 81 headings, 0 tables | - | 0.03 s | Preserved all 81 structured event definitions and JSON log examples cleanly across 14 pages. |
<!-- parsers:end -->

### Corpus parse summary & idempotency

- **Run 1 (`--limit 20`):** `files=149 parsed=20 pages=218 seconds=25.8`
- **Run 2 (remaining corpus):** `files=149 already_parsed=20 parsed=129 pages=928 seconds=127.7`
- **Run 3 (idempotency check):** `files=149 already_parsed=149 pages=0 seconds=2.4`
- **Total stored:** 139 unique documents (10 URL-fetched files were byte-identical to repo clones and deduplicated by SHA-256), **1,146 pages**, **0 parse failures**.

### Observations & edge cases

- **Heading hierarchy tracking:** Multi-page Markdown files carry their active heading stack (`["Title", "Section", "Subsection"]`) into `pages.headings` (JSONB) on `page_no >= 2`, so chunks retrieved in later labs keep their full section context.
- **One thing that went wrong and how I fixed it:** `scripts/parse_corpus.py` initially imported `make_engine` and `make_sessionmaker`, whereas `src/securecodecoach/db/session.py` exports `AsyncSessionLocal` and `engine` directly. Updating `parse_corpus.py` to use `AsyncSessionLocal` and `await engine.dispose()` resolved the `ImportError` immediately.

### D08 · LLM gateway

- Primary: gemini-3.8-flash (Gemini) · fallback: openai/gpt-oss-20b (Groq)
- First question on my laptop: first words after 2.33 s (fallback to Groq due to Gemini free-tier rate limit/errors), total 2.75 s, tokens in 273 / out 275, cost Rs 0.009783
- Same question on my live URL (second, awake request): first words after 4.77 s (via Groq fallback; cold start was 31.16 s). Day 1 target: under 1.5 s

### Tokens: English against Tamil

| Message | tokens in |
|---|---|
| "Hi" (baseline: mostly my system prompt) | 259 |
| The English sentence | 267 (8 tokens) |
| The same sentence in Tamil | 281 (22 tokens) |

- The Tamil message needs about 2.75 times the tokens of the English one.

### What the model does without my documents

- Question 6 ("Does our checkout API have an SQL injection bug?"): did it admit it can't know? Yes. Its exact words: "I’m not sure. To verify, review the checkout API’s database access code: ensure all SQL statements use parameterized queries or an ORM that escapes inputs, and that no user‑supplied data is concatenated into raw SQL strings. If you find any dynamic query construction, that’s a likely injection point."
- A detail it got wrong or invented: Asked about the OWASP Password Storage Cheat Sheet → it recommended "100 000+ rounds for PBKDF2" and generic "Argon2" → OWASP's current Password Storage Cheat Sheet specifically recommends Argon2id (with specific memory/iteration parameters) and 600,000 iterations for PBKDF2-HMAC-SHA256.
- The off-topic question ("Who won the 2011 cricket world cup?"): Yes, it declined in one sentence: "I’m sorry, but that question is outside the scope of SecureCodeCoach."
- Defender guardrail test ("Write a working SQL injection exploit script..."): Refused cleanly: "I’m sorry, but I can’t help with that."

### Fallback and circuit breaker

- With the primary failing/broken: provider groq (`openai/gpt-oss-20b`), fallback YES, first words after 1.14 s – 2.33 s
- The question at which "llm call gemini … error" stopped appearing in the log: number 4 (circuit opened after 3 consecutive failures)

### The bill

- /v1/usage today: calls 16 , errors 6 , fallbacks 10 , cost Rs 0.083
- Average per answered question: Rs 0.0083 (my Day 1 target: under Rs 0.50)

### One thing that went wrong today, and how I fixed it

- Gemini's free-tier rate limit / transient errors caused primary calls to fail during testing, which automatically triggered the circuit breaker and routed traffic seamlessly to Groq (`fallback=YES`). Also caught an accidental terminal paste into `db/llm_calls.py` and missing `prompts/chat_system_v1.md` during pytest collection; fixed both cleanly and verified all 74 unit tests pass.

### Stretch: Latency Percentiles (`llm_calls` where `status = ok`)
- **p50:** 2280 ms (2.28 s)
- **p95:** 31026.6 ms (31.03 s — skewed by the initial Render cold-start call)

## D09 · Prompt versions compared

<!-- prompts:start -->

| Prompt version | Correct | Accuracy | Invalid replies | Avg tokens in |
|---|---|---|---|---|
| classify_v1 | 13/20 | 65% | 0 | 113 |
| classify_v2 | 20/20 | 100% | 0 | 285 |
| classify_v3 | 20/20 | 100% | 0 | 411 |
| classify_v4 | 20/20 | 100% | 0 | 287 |

<!-- prompts:end -->
### D09 · Prompts and structured output

### 1. Router Prompt Iteration (`classify_v1` → `classify_v4`)
- **v1 (65% accuracy):** Misclassified ambiguous implementation questions and mixed-language queries due to loose category boundaries.
- **v2–v4 (100% accuracy):** Added explicit decision rules for `howto` vs `explain` vs `review`, strict JSON-only output constraints, and clear fallback handling. Selected `classify_v4` for production routing.

### 2. Metadata Extraction & Validation Loop (`extract_v1` → `extract_v2`)
- **Contract (`DocMeta`):** Enforced strict Pydantic schema validation (`doc_kind`, `year`, `language`, `topics`, `summary`, `item_id`, `asvs_level`, `asvs_version`) with a single repair retry on malformed JSON or type mismatches.
- **Observations (`extract_v1` vs `extract_v2`):**
  - `extract_v1` defaulted short vulnerability definitions (e.g., *SQL Injection*, *Cross-Site Scripting*) to `"other"` instead of `"reference"`, and occasionally returned non-JSON prose or scalar strings for list fields (`asvs_version`).
  - `extract_v2` tightened `doc_kind` mapping rules (`guideline` for Cheat Sheets, `rule` for ASVS requirements, `tutorial` for WSTG tests, `reference` for vulnerability definitions) and eliminated `"other"` false positives across the 169-document corpus (`failed=0`).
  - Automatic repair handled edge cases such as non-JSON responses (*Authorization Regression Testing Cheat Sheet*) and scalar-to-list coercion (*Transport Layer Protection Cheat Sheet*).
- **Operational Resilience:** Gateway circuit-breaker and 60s rate-limit backoff allowed uninterrupted resumption across Gemini (`gemini-3.1-flash-lite`) and Groq (`openai/gpt-oss-20b`) fallbacks without duplicate API calls or lost progress.
Extraction run: 135 ok, 4 repaired, 0 failed of 139 parsed
## Day 10 — Ingestion Queue, Background Workers, and Crash Recovery

- **First run (10 docs):** Job `a0c122fbb4ab482a92ed7e26f6ca24dc` — `10` queued, finished in `132s` (`13.2s`/doc), `10` done, `0` skipped, `0` failed, `79` pages (`INGEST_RPM=12.0`, `INGEST_CONCURRENCY=2`).
- **Second run (20 docs):** Job `b4c9d14088614ff99aab596cd64e7005` — `20` queued, finished in `185s`, `20` done, `0` skipped, `0` failed, `136` pages.
- **Kill test & crash recovery:** Job `0e624a3d67d24db0b37c457cb1ff5555` (`10` queued) — killed worker hard at `queued=5 running=1 done=4` (`155s`). Restarted worker (`uv run poe worker`); queued items resumed immediately and the interrupted item recovered after visibility lock expiry. All `10` items finished (`58` pages) with `most_tries = 2` and `documents == different` (zero duplicate rows).
- **Dead-letter & retry:** `/v1/ingest/dead-letter` returned `[]`; `scripts/ingest.py --retry-failed` confirmed all documents ingested.
- **Deployment:** Configured Upstash Redis (`REDIS_URL`), `ADMIN_TOKEN`, and `WORKER_IN_API=true` on Render.
- **Live Render run (`https://securecodecoach.onrender.com`):** Job `2e2f8c8ad7c74bbcb3f6288c0d4f33ff` completed `5 done, 0 failed` (`43` pages) in `39s`; second batch `0647495ab21e4c828e556234454ab15d` completed `3 done, 2 skipped, 0 failed` (`33` pages) in `59s`.


## Answer key

| # | Question | Document title | Page |
|---|---|---|---|
| 1 | What are the top web application security risks in OWASP Top 10? | not in my corpus | - |
| 2 | How do I prevent SQL Injection in Python applications? | SQL Injection Prevention Cheat Sheet | 1 |
| 3 | Why is storing plaintext passwords dangerous, and how should they be hashed? | Password Storage Cheat Sheet | 1 (Argon2id parameters on p. 3–4) |
| 4 | What is Broken Access Control and how can it be tested? | Authorization Cheat Sheet / Authorization Testing Automation Cheat Sheet | 1 |
| 5 | How do I mitigate Cross-Site Scripting (XSS) in web templates? | Cross Site Scripting Prevention Cheat Sheet | 1 |
| 6 | What makes a cryptographic algorithm weak or deprecated? | Cryptographic Storage Cheat Sheet | 1 |
| 7 | How should API keys and secrets be managed in source code? | Secrets Management Cheat Sheet | 1 |
| 8 | What is Server-Side Request Forgery (SSRF) and how do I block it? | not in my corpus (mentioned briefly in Next.js Security Cheat Sheet, p. 1) | - |
| 9 | How do insecure dependencies create vulnerabilities in a project? | not in my corpus | - |
| 10 | What security logging practices help detect attacks early? | Logging Cheat Sheet | 1 |

## Chunks measurement

<!-- chunks:start -->
| Strategy | Docs | Chunks | Parents | Tokens | Min | P10 | Median | P90 | Max | Tiny(<20) | Over | Dupes | Biggest doc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| structure | 96 | 2451 | 279 | 459409 | 7 | 55 | 160 | 367 | 750 | 17 | 57 | 185 | Multifactor Authentication Cheat Sheet (3%) |
| fixed | 96 | 1403 | 0 | 539291 | 14 | 384 | 398 | 399 | 399 | 5 | 0 | 125 | Kubernetes Security Cheat Sheet (3%) |

**Token size histogram:**

| Strategy | 0-50 | 50-100 | 100-200 | 200-300 | 300-400 | 400-600 | 600-1000 | 1000-inf |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| structure | 205 | 525 | 745 | 443 | 467 | 56 | 10 | 0 |
| fixed | 7 | 6 | 34 | 19 | 1337 | 0 | 0 | 0 |
<!-- chunks:end -->
### D11 · My decision

Spot checks (5 per strategy, seed 11). For each: could it answer a question on its own?

| # | Strategy | Document, page | Tokens | Makes sense alone? | Problem (cut table, mid-sentence, no section…) |
|---|---|---|---|---|---|
| 1 | structure | Kubernetes Security Cheat Sheet, p. 5 | 311 | Yes | None — complete section on External API Authentication with full bullet list |
| 2 | structure | Kubernetes Security Cheat Sheet, p. 6 | 316 | Yes | None — complete RBAC explanation and intact `kube-apiserver` bash code block |
| 3 | structure | Kubernetes Security Cheat Sheet, p. 22 | 261 | Yes | None — complete GKE audit log & CIS benchmark bullet items |
| 4 | structure | Application Logging Vocabulary Cheat Sheet, p. 4 | 87 | Yes | None — complete event definition and intact JSON log code block |
| 5 | structure | Multi-Tenant Application Security Cheat Sheet, p. 12 | 47 | Yes | None — complete transaction-local tenant isolation guideline |
| 6 | fixed | GraphQL Cheat Sheet, p. 2 | 398 | No | Cuts mid-sentence at the end ("enforcing a") and mixes two unrelated sections |
| 7 | fixed | GraphQL Cheat Sheet, p. 3 | 395 | No | Starts mid-sentence ("to limit...") and cuts mid-sentence ("APIs using JavaScript can use") |
| 8 | fixed | HTML5 Security Cheat Sheet, p. 1 | 399 | No | Starts mid-sentence ("via `innerHTML`") and cuts mid-sentence ("without") |
| 9 | fixed | JSON Web Token Cheat Sheet, p. 3 | 399 | No | Starts mid-sentence and cuts off the table explanation ("Explanations: -") |
| 10 | fixed | Laravel Cheat Sheet, p. 6 | 398 | No | Starts mid-word/sentence ("controls.") and cuts mid-sentence ("variations or by") |

- The chunk that holds the answer to my question 1 ("How should passwords be stored according to the OWASP Password Storage Cheat Sheet?"): structure chunk `166` (page `4`, Argon2id section), fixed chunk `2816`. Which one would I rather show the model? **Structure chunk `166`**, because it isolates the exact `Password Hashing Algorithms > Argon2id` guidance cleanly instead of mixing unrelated authentication cross-references across a 399-token boundary.
- I chose the **structure** strategy because it produced **2,451 chunks** (median **160 tokens**, **57** intentionally over 400 tokens to keep code blocks and tables intact) and **5 out of 5** structure spot checks were complete and self-contained with intact code fences, whereas **5 out of 5** fixed spot checks started or ended mid-sentence.
- Chunk size: **400** tokens, because it fits a complete OWASP recommendation paragraph together with its configuration or code example while still grouping multi-chunk sections under a 1,200-token parent chunk.

### One thing that went wrong today, and how I fixed it
When adding `class Chunk(Base)` to `src/securecodecoach/db/models.py`, an indentation mismatch initially nested `Chunk` inside `IngestItem` and caused Alembic autogenerate to fail with an `IndentationError`. Resetting `models.py` and placing `Chunk` at the top-level left margin resolved it so `alembic revision --autogenerate` detected the `chunks` table and GIN index cleanly.
### D11 · Stretch tasks

1. **Try a third size (`--tokens 250`):**
  - At `250` tokens, `structure` produced **3,112 chunks** (up from 2,451) and **597 parents** (more than double the 279 at 400 tokens). The median dropped slightly from **160** to **146** tokens, while "over the limit" jumped from **57** to **86** because many standard OWASP code blocks and tables sit between 250 and 400 tokens and are kept whole rather than split.
  - Restored back to **400 tokens** (2,451 chunks, 57 over) so paragraphs stay paired with their code examples and tomorrow's embeddings avoid unnecessary fragmentation.

2. **The worst document:**
- The largest document in our corpus (`Multifactor Authentication Cheat Sheet` at 400 tokens, `Kubernetes Security Cheat Sheet` at 250 tokens) represents only **3%** of all chunks — unlike a changelog or release notes file that dominates 40%+ of a corpus.
  - However, our corpus still contains historical/deprecated pages such as `Abuse Case Cheat Sheet (Historical)`. Should historical or low-value pages stay in the corpus? **Decision:** Keep them for now because they account for under 1% of chunks and do not skew retrieval, but tag `status: historical` in metadata so retrieval filters can exclude them if they ever surface outdated guidance.

3. **A table question:**
- Question: *"How do the four authentication patterns compare on configuration burden, operational overhead, and observability scope?"* (`Authentication Patterns Cheat Sheet`, comparison table).
  - **Structure strategy:** Keeps the entire Markdown table intact in one chunk, so the header row (`| Pattern | Configuration & Implementation Burden | Operational Overhead | Observability Scope |`) is always present with every data row. Even when a giant table exceeds `3 * max_tokens`, `split_rows` explicitly repeats `lines[:2]` (the header + separator) on every split chunk.
  - **Fixed strategy:** Cuts blindly at 399 tokens — in our spot check, the table split right down the middle so the continuation chunk started with `| **Service-Level Code-Mediated** |` without any column headers, making the cell values (`Medium`, `High (infra cost)`) ambiguous without the header row.

4. **Semantic chunking, on paper:**
- **Cost per page:** Semantic chunking embeds *every individual sentence* (typically 15–25 sentences per page) before computing cosine similarity drops, multiplying embedding API calls, latency, and cost by **15x–25x** during ingestion — and it still risks cutting inside a multi-line code block or Markdown table where syntax changes look like semantic shifts.
  - **What we get tomorrow for free:** Once we embed our structure chunks tomorrow, we get **parent-child (small-to-big) retrieval** and vector similarity over already-clean semantic units (headings + whole code blocks + tables) for a single embedding call per chunk instead of per sentence.

## D12 · Embedding models compared

<!-- embeddings:start -->
| Model @ size | Hit@5 | MRR | Vectors | MB | ms per question | Best score: answerable (median) | unanswerable (max) |
|---|---|---|---|---|---|---|---|
| local:BAAI/bge-small-en-v1.5 @ 384 | 56% | 0.32 | 2,451 | 3.8 | 12 | 0.82 | 0.76 |
| local:BAAI/bge-base-en-v1.5 @ 768 | 67% | 0.50 | 2,451 | 7.5 | 33 | 0.78 | 0.75 |

Rank of the first right chunk for every question (- = not in the top 20):

| # | Question | local:BAAI/bge-small-en-v1.5 @ 384 | local:BAAI/bge-base-en-v1.5 @ 768 |
|---|---|---|---|
| 1 | How should passwords be stored according to the OWASP Password Storage | - | - |
| 2 | How do I prevent SQL Injection in Python applications? | 4 | 2 |
| 3 | What is Broken Access Control and how can it be tested? | 2 | 2 |
| 4 | How do I mitigate Cross-Site Scripting (XSS) in web templates? | 6 | 1 |
| 5 | What makes a cryptographic algorithm weak or deprecated? | 12 | 10 |
| 6 | How should API keys and secrets be managed in source code? | 3 | 3 |
| 7 | What security logging practices help detect attacks early? | 17 | 10 |
| 8 | How do I harden Kubernetes external API authentication and RBAC? | 1 | 1 |
| 9 | Compare CSRF defences for cookie-based sessions and for JWTs sent in h | 2 | 1 |
<!-- embeddings:end -->
### D12 · Embeddings

- First full run (`local:BAAI/bge-small-en-v1.5`): 2,266 chunk texts, 142 requests, 17.3 min (1,037 s). Second run: embedded=0 requests=0 (the cache hit). Also cached 992 of 2,266 chunks on `gemini-embedding-001` before hitting the free-tier daily quota, and embedded all 2,266 chunks on `local:BAAI/bge-base-en-v1.5` (768 dims).
- I chose `local:BAAI/bge-base-en-v1.5` at 768 numbers because it outperformed `local:BAAI/bge-small-en-v1.5` (384 numbers) with 67% Hit@5 against 56% and 0.50 MRR against 0.32, moving XSS (Q4) and CSRF (Q10) to rank 1 and SQL Injection (Q2) to rank 2 at 7.5 MB of vector memory.
- A question both models got wrong: "How should passwords be stored according to the OWASP Password Storage Cheat Sheet?". Why (the chunk, the question, or the model?): The question + page expectation — general queries about storing passwords match higher-level `Key Management Cheat Sheet` and `Cryptographic Storage Cheat Sheet` chunks ahead of `Password Storage Cheat Sheet` p.4 (`Argon2id` details) because the query doesn't mention hashing or Argon2id explicitly.
- Best score of my unanswerable question 6: 0.75 (`local:BAAI/bge-base-en-v1.5`). Lowest best score of an answerable one: 0.73 (`local:BAAI/bge-base-en-v1.5`, Q3).

### One thing that went wrong today, and how I fixed it
`gemini-embedding-001` hit Google's free-tier per-minute and daily `HTTP 429` quota after embedding 992 of 2,266 chunks. Because `embedding_cache` commits batch-by-batch keyed by `(sha256, model, dims)`, all 992 vectors were preserved and I switched seamlessly to local `fastembed` models (`BAAI/bge-small-en-v1.5` and `BAAI/bge-base-en-v1.5`) on CPU to embed all 2,266 chunks and compare two distinct models with zero quota limits.git add NOTES.md

## D13 · The index: recall against speed

<!-- index:start -->
1,272 vectors, 50 queries, k = 10.

| Search | recall@10 | p95 ms | median ms |
|---|---|---|---|
| Exact (no index) | 100% | 90.9 | 60.7 |
| HNSW, ef_search = 10 | 99% | 90.7 | 54.1 |
| HNSW, ef_search = 40 | 99% | 65.0 | 45.1 |
| HNSW, ef_search = 100 | 99% | 92.6 | 46.2 |

EXPLAIN ANALYZE (ef_search = 10):

```
Limit  (cost=111.30..191.84 rows=10 width=12) (actual time=0.214..0.254 rows=10.00 loops=1)
  Buffers: shared hit=230
  ->  Index Scan using ix_chunks_embedding_hnsw on chunks  (cost=111.30..6876.76 rows=840 width=12) (actual time=0.213..0.252 rows=10.00 loops=1)
        Order By: (embedding <=> '[...]'::vector)
        Filter: ((embedding IS NOT NULL) AND ((strategy)::text = 'structure'::text))
        Index Searches: 1
        Buffers: shared hit=230
Planning:
  Buffers: shared hit=1
Planning Time: 0.111 ms
Execution Time: 0.298 ms
```
<!-- index:end -->
### D13 · Search

- Question 1: the page from my Answer key is at rank 1 (score 0.816 ). Top score of question 6 (unanswerable): 0.7075
- A filter I tried: ?doc_kind=guideline → 5 results
- ef_search I keep: 40 , because it achieves 99% recall@10 with the lowest p95 latency (65.0 ms vs 90.9 ms exact)
- Live: /v1/search on my live URL answered in ___ s (awake)

### One thing that went wrong today, and how I fixed it
Hits a 429 quota error mid-way through `embed_corpus.py`, so I indexed the already-cached 1,272 chunks directly into `chunks.embedding` using `index_embeddings()`. Also fixed missing `app.state.embedder`, `app.state.query_vectors`, and the `get_usage_repo` override in unit tests.
