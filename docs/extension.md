# AgriVibe extension design — Cases 2 and 6

## Scope and problem

**Case 2: Slow and Broken Tools.** A slow FieldSat tool or unavailable specialist should not block the entire answer or lead to fabricated measurements. Repeated read-only calls should avoid redundant external requests.

**Case 6: Old and New Documents.** Fertiliser rules, cultivation guides and farm records change between seasons. A current answer must not silently use an older policy; a historical answer must retrieve its correctly dated source with citations. The documents in `corpus_extra/` are explicitly fictional teaching data.

## Architecture

```mermaid
flowchart TD
 F[Farmer / Gradio frontend :7860] -->|HTTP /chat| B[FastAPI backend :8000 - private]
 B --> G[Guardrails, requirements, memory, Langfuse trace]
 G --> O[Orchestrator]
 O -->|bounded specialist call| W[Weather specialist]
 O -->|bounded specialist call| S[Farm Context specialist]
 O -->|bounded specialist call| K[Knowledge / FieldOracle]
 O -->|after evidence| A[Advisory specialist]
 W --> C[Read-only tool result cache - TTL]
 S --> C
 C --> M[FieldSat MCP :8001 - private]
 K --> V[Version-filtered Pinecone retrieval]
 V --> P[(Pinecone index: fieldoracle)]
 O -->|partial answer + missing specialists| F
 G -.-> L[(Langfuse: production traces)]
```

The EC2 deployment comprises `frontend`, `backend` and `fieldsat` in `compose.yaml`; only frontend port 7860 is mapped externally. The backend calls FieldSat at `http://fieldsat:8001/mcp`. The diagram shows logical flow; the cache operates around eligible read-only tool calls.

## Case 2 implementation

- `SPECIALIST_TIMEOUT_S` (positive float, default **8 seconds**) bounds the duration of individual specialist calls; a timeout creates a missing finding and the orchestrator carries on. The `/chat` response has a `missing` list and a disclosure in the answer.
- `ToolResultCache` in `backend/src/agrivibe/core/tool_cache.py` caches **successful read-only results**, keyed by tool name and canonicalized arguments; TTL from `TOOL_CACHE_TTL_S` (default **60 seconds**). Failed calls are not cached. Identical arguments can hit the cache; different field IDs produce different keys.
- Fakes and tests cover timeout/failure continuations, missing evidence, cache TTL, distinct keys, and failed-call exclusion. Model/tool call limits and existing guardrails remain in effect.
- `SL-PADDY-SLOW` is a demo-mode fixture. Earlier specialist timeout around 8 seconds was observed, **but an earlier complete request took about 56.6 seconds**, so the specification's roughly 8–10-second **end-to-end** expectation has **not** been conclusively met. Do not mislabel it as passed.

## Case 6 implementation

- Three fictional superseded PDFs under `corpus_extra/`: old subsidy circular, old paddy cultivation guide, old Minneriya farm record. `metadata.json` records category, `status=old`, `effective_from` and exclusive `effective_until`.
- `POST /documents` validates and persists document-version fields. `KnowledgeService.index_pdf` uses stable identifiers; isolated integration checking reindexed the same three PDFs twice and confirmed no duplicate-count growth, stored metadata and the same chunk IDs (six vectors, two per PDF).
- `backend/src/agrivibe/db/vectorstore.py` applies Pinecone metadata filters before optional reranking. Current-only (`include_old=false`) selects current version-tagged records. Historical searches (`include_old=true`, optional `as_of`) can use older documents, excluding chunks outside their known effective period.
- FieldOracle's system and search-tool instructions now identify a past season, previous policy or dated circular as historical **even without the word “old”**, while keeping the default current-only. It must cite retrieved passages, name old versions, and disclose fictional sources.
- **Important discovered limitation:** the legacy 101 starter vectors were ingested without version metadata. Searches requiring `status=current` therefore exclude them until a deliberate provenance-aware migration. An `FS/2026/07` current deadline was **not verified**; no current deadline should be invented.

## Design decisions and trade-offs

| Decision | Alternative | Rationale / trade-off |
|---|---|---|
| Specialist-level timeouts with partial answers | Wait indefinitely / fail entire chat | Protects against blocking, but loses relevant evidence if model latency exceeds budget. |
| In-memory TTL result cache for read-only FieldSat tools | Always call provider / distributed Redis cache | Cheap and simple in one backend worker, but resets on restart and does not share across replicas. |
| Default current-only Pinecone filter | Retrieve old and new together | Reduces accidental use of superseded rules, but requires migration of legacy documents. |
| `include_old` + historical cutoff | Separate Pinecone index for each year | Simple API and query policy; relies partly on LLM to select temporal arguments, so regression tests matter. |
| Stable document IDs with version metadata | Blind append on every upload | Prevents vector count growth on repeated uploads; incorrect source metadata would still be a data-quality issue. |
| Isolated integration namespace | Test directly in production namespace | Protects production data; needs separate controlled ingestion in production. |

## Known limitations and next steps

1. A documented 8-second specialist timeout does not guarantee an 8–10-second full request; additional model/tool orchestration adds latency. The deployed general demo used an explicit 30-second specialist timeout for functional tests.
2. Legacy starter records missing `status` / effective dates are invisible to current-only searches. Do not label those records `current` without establishing provenance and time validity.
3. Historical intent remains an LLM tool-argument decision; the post-fix 3/3 fresh-chat success is encouraging but not a mathematical guarantee.
4. This deployment uses HTTP on a changing EC2 public IP, with no HTTPS/authentication; it is an assessment demonstration, not a public production farming service.
5. Conversation memory and cache are process-local; restarts may reset conversational state and cached results.

For actual observed results and unresolved acceptance checks see [evaluation.md](evaluation.md).
