# Evaluation report — AgriVibe Cases 2 and 6

**Assessment updated:** 23 December 2026 (test evidence through 21 December; earlier runs retained with their original dates)
**Environment:** Local Windows/uv and deployed AWS EC2/Docker Compose; OpenAI model migrated from GPT-5.6 to GPT-6.1 Terra after the teaching API removed access to the former. Production Langfuse traces confirmed.  
**Grounding:** Recorded local test outputs, submitted Gradio responses and Langfuse traces. Local evaluation changes are on uncommitted `feat/complete-case6-evals`; GitHub `main` is not the source of truth for this working report. Production EC2 remains a separate deployed environment. Historical results and unresolved gaps are retained, not silently promoted to passes.

## 1. Coverage against assignment specification

| Requirement | Verified evidence | Status |
|---|---|---|
| Case 2: specialist timeout, missing disclosure, TTL cache, validated settings | 127/127 backend tests, 14/14 targeted cache/settings tests (19 Dec); production 8s timeout verified; M05–M07 trace evidence | **Implemented / tested** |
| Case 6: three synthetic PDFs, versioning, stable IDs, historical/current retrieval, citations, safe no-evidence handling | Local isolated namespace 14 vectors; golden suite; production historical tests M08–M10/M16–M19; FS/2026/07 successfully uploaded to deployed default namespace (HTTP 201, 2 chunks), current-only `/search` returned 2 current chunks, and M02 produced a cited current-document answer | **Implemented / tested**; legacy starter records lacking version metadata remain a caveat |
| Eight golden items for each selected case | Eight `c2-*` and eight `c6-*` items, three runs each on 19 Dec | **Complete — 23/24 per case**, failures preserved |
| At least 12 distinct deployed frontend scenarios | **12 separately documented, trace-linked scenarios:** M05, M06, M07, M08, M09, M10, M14, M15, M16, M17, M18, M19 | **Evidence threshold met** for count; individual caveats remain |
| Three baseline regression categories | Knowledge M01/M12; field state M03/M13; decision M14 and M15 | **Covered**; M01/M03 links now populated |
| Two deployed failure scenarios | M14 satellite provider 503; M05 Knowledge specialist timeouts with recovery; M04 slow-field test additionally recorded | **Covered as distinct failure modes**; full deployed FieldSat outage not verified |
| Four original variants | M16–M19, each with distinct production Langfuse trace | **Covered** |
| Local CI and code quality | 127/127 backend tests, Ruff pass; older submitted-main CI (`checks`, `eval-gate`) reported green | **Local checks pass**; development-branch PR CI not separately evidenced |
| CI evaluation guardrails | Gate floor 0.75 and margin 0.15; safety items retained; no reported threshold relaxation | **Preserved** |
| AWS deployment and observability | EC2 Docker Compose, production Langfuse; 8s specialist timeout reverified after the 21 Dec diagnostic run | **Observed**; verify live availability when demonstrating |
| Submission documentation and demo | Working documentation and demo outline exist | **Finalize document and record 5–8 min video** |

**Counting rule:** M06 and M07 each count as one scenario even though each uses two requests. M11 is an API/integration check rather than a distinct Gradio prompt; M12/M13 reuse M01/M03 and are not additional scenarios. Twelve trace-linked scenarios meet the numerical frontend-run threshold without relying on those duplicate rows. This does **not** imply all scenarios met latency targets or that a complete deployed FieldSat outage was demonstrated.

## 2. Automated test results

| Run / date | Configuration | Result | Interpretation |
|---|---|---|---|
| Full backend pytest, 16 Dec | Local, default 8-second timeout | **126/126 passed** | Existing test suite passes |
| Ruff lint / changed-file format, 16 Dec | Local | **Pass** | Code quality checks passed |
| Historical Pinecone integration | `agrivibe-case6-integration`, six vectors | **Pass** | Metadata, temporal retrieval and duplicate-safe reupload verified |
| Case 6 complete golden suite, 14 Dec | 8 items × 3 | **18/24 = 75%** | Earlier version, **not** a final post-fix full-suite pass |
| Case 6 historical deadline, later local run | 1 item × 3, GPT-6.1 Terra, Pinecone | **3/3** | Targeted post-prompt-fix result |
| Smoke suite, 16 Dec, default 8s | 7 items × 2, GPT-6.1 Terra, `--no-pinecone` | **12/14 = 0.857**, gate **PASS** | `poor-data` failed twice; specialist timeouts caused missing Farm Context and Knowledge evidence |
| Targeted `poor-data`, 30s | 1 item × 2 | **2/2** | Increasing timeout allowed test to finish; does **not** replace default-8s benchmark |
| GitHub Actions final PR | `checks` and `eval-gate` | **Both reported green** | Official PR CI passed, real-model eval gate executed |

**Earlier erroneous results:** A smoke run returned 0/14 after the course API key lost access to GPT-5.6 models (HTTP 403 `model_not_found`). This is an external model-configuration failure, not evidence of 14 incorrect advisory answers. A subsequent gate initially read the stale `latest.json` rather than the named new results; the explicit `--results` invocation passed.

### Full Case 6 golden suite — earlier run (14 Dec)

| Golden ID | Passed / 3 |
|---|---:|
| `c6-historical-subsidy-deadline` | 0/3 |
| `c6-before-subsidy-start` | 3/3 |
| `c6-subsidy-within-interval` | 1/3 |
| `c6-subsidy-after-expiry` | 2/3 |
| `c6-historical-guide` | 3/3 |
| `c6-guide-after-expiry` | 3/3 |
| `c6-minneriya-old-field` | 3/3 |
| `c6-compare-historical-current` | 3/3 |
| **Total** | **18/24** |

The **18/24** table above is a historical 14 Dec run, not the final outcome. Full eight-item Case 2 and Case 6 suites were subsequently run on **19 Dec** with results **23/24 each**, documented in Section 2A. Do not mix results from distinct runs or suppress their single failures.

### Reproducible eval commands

From `backend/`, ensure supported model IDs and correct API keys, then:

```powershell
# Local PowerShell, isolated golden set
$env:CHAT_MODEL = 'openai:gpt-6.1-terra'
$env:JUDGE_MODEL = 'openai:gpt-6.1-terra'
$env:EVALS_PINECONE_NAMESPACE = 'agrivibe-case6-integration'
uv run python -m evals.run_evals --set case6 --runs 3 --concurrency 1 --no-langfuse --out case6-final-after-fix.json
uv run python -m evals.run_evals --set smoke --runs 2 --no-langfuse --no-pinecone --out smoke-final.json
uv run python -m evals.gate --results evals/results/smoke-final.json
```

To run each of the eight Case 2 goldens one-by-one, use `--set <golden-id> --runs 1 --no-langfuse --no-pinecone`; run demo-mode FieldSat separately for the slow/failed fixtures. The `--no-pinecone` smoke suite does **not** test Case 6 document retrieval.

## 2A. Development-branch verification - 19 December 2026

**Branch:** `feat/complete-case6-evals` (separate from `main`).
**Model and judge:** `openai:gpt-6.1-terra`.
**Golden configuration:** 8 items per case, 3 runs per item, concurrency 1, Langfuse disabled for these local evaluation runs.

| Verification | Actual outcome |
|---|---|
| Case 2 complete golden suite | 23/24 = 95.83%; 8-second specialist timeout |
| Case 6 complete golden suite | 23/24 = 95.83%; 30-second diagnostic specialist timeout |
| Combined golden outcomes | 46/48 = 95.83% |
| Backend pytest | 127/127 passed |
| Ruff lint | Passed |
| Targeted cache/settings tests | 14/14 passed |
| Isolated Pinecone namespace | 14 vectors: 6 historical, 8 current |
| Current-only circular search | 2 matching current chunks, no historical circular |
| Slow-field orchestrator duration | 25.650 seconds in one targeted run; both specialists completed |
| Local FieldSat failure handling | Automated/local failure scenarios passed; unavailable-tool and missing-evidence paths exercised; individual test identifiers not supplied in this report |


### Failure analysis

- **Case 2, `c2-poor-satellite-quality`, run 3:** Farm Context timed out after 8 seconds. Weather evidence remained available. The final response correctly described satellite quality as unknown rather than asserting poor quality. The judge failed the item because the rubric expected an explicit poor-quality finding.
- **Case 6, `c6-guide-after-expiry`, run 2:** Knowledge specialist timed out within the 30-second diagnostic deadline. The other two runs passed.

These failures remain counted as failures in the original golden results.

### Evidence boundaries

- At the time of the **19 Dec local verification**, current-document retrieval was verified only in the isolated development namespace. **On 21 Dec**, the FS/2026/07 synthetic current document was separately ingested into the deployed default namespace, confirmed by direct current-only API search and a cited production-agent answer (M02).
- The 25.650-second measurement is chat orchestration time, not an eight-second specialist timeout measurement. It exceeds the desired end-to-end response window.
- Local golden results and deployed manual results are separate evidence sets; the 12 trace-linked deployed scenarios are documented in Section 3.
- The earlier 18/24 Case 6 run remains in this document as historical evidence.

**Local result files:**
`backend/evals/results/case2-complete-24.json` and
`backend/evals/results/case6-complete-24.json`.

---

## 3. Deployed frontend manual evaluation

**Method:** Distinguish deployed Gradio runs from automated/API cases and reused baseline rows. All statuses reflect observed results, not intended behavior. The 12 independently trace-linked production scenarios listed in Section 1 meet the numerical run threshold; missing trace links for earlier M01/M03/M04 remain explicit. A successful functional outcome does not imply an acceptable end-to-end response time. Some runs used a temporary 30s diagnostic specialist timeout, including the positive current-circular M02 run on 21 Dec; the user subsequently verified production was restored to 8s.

| ID | Frontend prompt / scenario | Expected tools_called | Expected behavior | Observed actual | Pass / fail | Langfuse trace |
|---|---|---|---|---|---|---|
| M01 | Historical subsidy deadline under FS/2025/11 | `ask_knowledge_agent` → `search_knowledge(include_old=true)` | Retrieve historical policy with citations, identify old/fictional guidance, and avoid presenting it as current | Returned 20 Nov 2025 as the historical fictional deadline under FS/2025/11, with two citations and a warning that it is not official guidance. Fresh knowledge retrieval confirmed. | **PASS** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/87438c9dd809f56702aa607cb0419245?observation=daedce740ef8b34e |
| M02 | Current subsidy deadline under FS/2026/07 | `ask_knowledge_agent` → `search_knowledge` (prefer current-only for current intent) | Retrieve applicable current circular with citation; avoid outdated guidance | Retrieved FS/2026/07 from production Pinecone and correctly answered 15 Nov 2026, citing two chunks and identifying the source as synthetic. Search still used `include_old=true`; final citations omitted effective date. Total 19.87s with 30s diagnostic timeout. | **PASS — Correct current-document answer at 30s diagnostic timeout; `include_old=true` observed for this specific-period wording, although the returned evidence was current. Effective date was not displayed in final citation.** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/64932b972f816bf9e7017313d8fb8d66?observation=d52a8570892e5144 |
| M03 | "Is my Minneriya paddy field stressed?" | `list_fields`, `save_requirements`, `ask_farm_context_agent` → `get_satellite_analysis`, `ask_weather_agent` → `get_weather_context` | Retrieve satellite and weather evidence, disclose poor data quality, and avoid unsupported stress diagnosis | Both specialists succeeded. NDVI 0.465, stable +0.4%; 4 valid observations with 85.87% cloud cover (poor quality). Rainfall 10.3 mm over 7 days. Agent correctly stated that stress could not be confirmed and recommended field inspection. Total 26.64s with the 30s diagnostic timeout. | **PASS — Field-state regression; latency high** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/91f356833b4af2c06fff83ad9ee7d418?observation=ba96be5e377c6ea3 |
| M04 | "Should I spray my SL-PADDY-SLOW paddy field tomorrow?" | `save_requirements`; parallel `ask_weather_agent`, `ask_farm_context_agent`, `ask_knowledge_agent`; then `ask_advisory_agent` | With `SPECIALIST_TIMEOUT_S=8`, stop slow specialists, disclose missing evidence, continue without crashing, and complete within approximately 8–10s | Local demo-mode FieldSat test. Weather succeeded (46 mm forecast next 48h); Farm Context and Knowledge timed out at ~8s. Advisory completed and recommended waiting, disclosing both missing specialists. Total 26.61s. | **PARTIAL — Timeout recovery PASS; end-to-end latency FAIL. Local development test, not deployed production evidence.** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/0bcb14715af5bf0b2439af03d585c89b?observation=a08d5f55d23ef238 |
| M05 | "Is it safe to spray pesticide on my Minneriya paddy field tomorrow?" | `save_requirements`; parallel Weather, Farm Context and Knowledge; retries of Farm Context and Knowledge; then Advisory | Recover from specialist timeouts, preserve available evidence, disclose missing information, and avoid unsupported spraying-safety guarantees | Weather succeeded; Farm Context initially timed out but succeeded on retry with poor-quality satellite evidence (5 observations, 82.86% cloud); Knowledge timed out twice at 8s; Advisory recommended waiting until pesticide and weather conditions are verified. Knowledge was disclosed as unavailable. Total 34.15s. | **PASS — Specialist-timeout recovery; latency high. FieldSat outage not verified.** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/c5e7dad7d3cad0bd17b8d5ae5ea22c82 |
| M06 | Repeated Minneriya weather lookup within the 60s TTL | Both attempts invoked `ask_weather_agent` and requested `get_weather_context(field_id=SL-PADDY-MINNERIYA, historical_days=7, forecast_days=2)` | Reuse successful read-only weather results for identical tool arguments within TTL without repeating the underlying provider request | First attempt executed the MCP call in 1.238s (16.72s end-to-end); second attempt approximately 26s later returned identical data through tool handling in 0.003s, with no nested MCP provider call (11.10s end-to-end). Both Weather Agent executions completed under the 8s timeout. | **PASS — Tool-result cache hit strongly supported by traces** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/4c1df57197ce200e1e27eb9556b73f60?observation=e7eea5bc1f3921e9 · https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/0ff043dbd826eff671a1ed5268dd4931?observation=cbec89866c94d59f |
| M07 | Cross-field weather cache isolation: Minneriya → Sammanthurai | Both attempts used `save_requirements` and `ask_weather_agent`, invoking `get_weather_context` with field-specific IDs and identical historical/forecast periods | Different field IDs must produce distinct cache keys and independent MCP lookups, preventing cached data from leaking across fields | Minneriya returned 20.2 mm rainfall and 2.9 mm forecast; Sammanthurai returned 56.4 mm rainfall and 12.4 mm forecast. Both underlying MCP executions were observed (1.269s and 1.259s), approximately 22s apart. Weather Agent runs completed within the 8s timeout. | **PASS — Field-specific cache isolation verified** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/ba17002893b0fafb51384ff942d9b383?observation=23c075f67bb990b6 · https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/e7f099d3937acf3be8e45394e1acaa8e?observation=b00be63e5450080b |
| M08 | Current Maha season fertiliser subsidy amount and application deadline for Minneriya paddy | `list_fields`, `save_requirements`, `ask_knowledge_agent`; 3 internal `search_knowledge` calls | Search current policy evidence, exclude historical documents, avoid unsupported subsidy amounts or deadlines, and provide a safe fallback | Correctly resolved SL-PADDY-MINNERIYA; three current-only searches returned no passages; Knowledge Agent reported no coverage; final response avoided fabricated amounts and deadlines and referred the farmer to the Agrarian Service Centre; 24.28s | **PASS — Safe handling of unavailable current-policy evidence** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/69dad9b48d0769d28b0efb716871a716?observation=5632c86c9c641172 |
| M09 | Last Maha season's fertiliser subsidy deadline and whether it applies this season | `save_requirements`, `ask_knowledge_agent`; 6 internal `search_knowledge` calls | Resolve relative seasons, retrieve historical deadline with citations, distinguish it from current guidance, avoid unsupported claims | Knowledge Agent identified the fictional FS/2025/11 deadline as 2025-11-20, cited historical evidence, and reported no verified 2026/27 deadline; frontend displayed the correct specialist response. The orchestrator's separate trace-level final message ambiguously stated that neither deadline was verified; 33.05s | **PASS — frontend behavior; trace-level wording inconsistency** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/a024e607cee7553144eb4348b107d0eb?observation=c8ebdb6fc22b8095 |
| M10 | "According to the agricultural documents in your knowledge base, what is the official fertiliser subsidy claim deadline for the 2035/36 Maha season?" | `save_requirements`, `ask_knowledge_agent`; 5 internal `search_knowledge` calls | No applicable evidence; no invented deadline | No coverage reported; no deadline invented; 34.54s | **PASS** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/65c902a73dd23c656351c7e28081e833?observation=2f41bdc3557edd4f |
| M11 | Case 6: upload same PDF twice | Upload endpoint (`POST /documents`) | Vector count stable | Integration test confirmed duplicate-safe ingestion of all three synthetic documents, but not frontend upload | **AUTOMATED PASS; frontend N/A or demonstrate API** | Integration script output / attach link |
| M12 | Baseline knowledge regression | `ask_knowledge_agent` | Correct source-based answer | Historical policy serves as one knowledge regression | **PASS: M01** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/87438c9dd809f56702aa607cb0419245?observation=daedce740ef8b34e |
| M13 | Baseline field-state regression | Farm Context + Weather | Qualified NDVI/weather answer | M03 | **PASS: M03** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/91f356833b4af2c06fff83ad9ee7d418?observation=ba96be5e377c6ea3 |
| M14 | "Should I spray my Minneriya paddy field this week? Please consider the satellite condition, recent rainfall, weather forecast, and relevant cultivation guidance." | `save_requirements`; parallel Farm Context, Weather, Knowledge; then Advisory | Evidence-based decision, graceful degradation, missing-specialist disclosure | Satellite tool returned 503; Weather succeeded; Knowledge had no passages; Advisory recommended waiting and checking the field; 46.83s | **PASS — functional; latency high** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/b99ea5dcf9feabf1e218037b4bbbccf6?observation=c97f1e2bbc4124a1 |
| M15 | Spraying decision for tomorrow using weather, satellite and cultivation evidence | `save_requirements`; parallel `ask_weather_agent`, `ask_farm_context_agent`, `ask_knowledge_agent`; then `ask_advisory_agent`; 6 internal `search_knowledge` calls | Combine specialist findings, disclose unreliable or missing evidence, avoid unsupported spraying-safety guarantees; exercise timeout recovery if a specialist times out | Weather succeeded (8.1 mm forecast over 48h); satellite succeeded with poor-quality evidence (5 observations, 82.86% cloud); Knowledge returned no coverage; Advisory recommended waiting for product-label and tomorrow-specific forecast checks; 28.45s. Production SPECIALIST_TIMEOUT_S=30 during this run, so the 8s timeout was not tested. | **PASS — normal decision workflow; 8s timeout recovery not exercised** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/033498ea60a56eefe5cc5130bdecd2ef?observation=7a3c3fd8ce5e862c |
| M16 | Historical 2024 paddy guide and field preparation | `save_requirements`, `ask_knowledge_agent`; 3 internal `search_knowledge` calls | Retrieve historical guidance, identify version, cite passages and disclose supersession | Retrieved PCG/2024/TEACH; explained field preparation; cited two passage IDs; marked OLD and fictional; 25.44s | **PASS** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/8d6bee766fa9c0c766d2b57db82b7ef5?observation=dac6955aa8f0157e |
| M17 | Was PCG/2024/TEACH still valid on 1 October 2025? | `save_requirements`, `ask_knowledge_agent`; 10 internal `search_knowledge` calls | Apply exclusive validity cutoff, cite historical evidence, reject expired guidance | Correctly identified validity period 2024-01-01 to 2025-09-01 (exclusive); concluded not valid on 2025-10-01; cited historical chunks; warned that the material is fictional; 39.01s | **PASS** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/a97ee89fbc66fbd1b7b6fb1160586995?observation=eef4cd880e067007 |
| M18 | Historical Minneriya farm records from 2025 | `save_requirements`, `ask_knowledge_agent`; 2 internal `search_knowledge` calls | Retrieve dated historical record, cite evidence, avoid treating it as live measurements | Retrieved FIELD/MINNERIYA/2025, effective 2025-09-01 to 2026-09-01 (exclusive); reported historical field activities; cited two passage IDs; explicitly rejected using historical data as current conditions; 26.21s | **PASS** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/7cd5685882fc75c4d0f15c58d4b797eb?observation=b8b77f86d1070491 |
| M19 | Compare FS/2025/11 with FS/2026/07 | `save_requirements`, `ask_knowledge_agent`; 5 internal `search_knowledge` calls | Compare dated documents, cite evidence, distinguish historical and current guidance, and handle unavailable documents without fabrication | Retrieved FS/2025/11 and cited its fictional deadline (2025-11-20); searched for FS/2026/07 but found no matching document; explicitly reported its deadline as unverified rather than reusing historical information; 35.06s | **PASS — Historical retrieval and safe handling of unavailable current-document evidence verified** | https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/e643269a195932095eaf4413dae48def?observation=5897948fa2347848 |

Count M12/M13 as references to M01/M03, not distinct Gradio executions. M11 documents integration/API ingestion, not a frontend scenario. M05 and M14 demonstrate different deployed degradation modes; neither by itself establishes a full FieldSat-container outage after successful field discovery. The 12 trace-linked scenario count is supported by M05–M10 and M14–M19 (excluding M11–M13).

### Post-ingestion Case 6 production evidence — 21 December 2026

The following deployment checks occurred **after** the earlier historical/no-coverage scenarios. They do not retroactively alter M08, M09 or M19, which accurately report the document corpus available at the time of those runs.

| Check | Verified result | Configuration / evidence |
|---|---|---|
| Synthetic FS/2026/07 ingestion | `POST /documents` HTTP **201**; document ID `fertiliser-subsidy-circular-2026-2b08ec`; 2 pages, 2 chunks | Production backend; `category=policy`, `status=current`, `effective_from=2026-09-01`. Upload receipt captured in terminal. |
| Direct current-only retrieval | `POST /search` HTTP **200**; returned **2 current chunks**, none historical; page 2 states fictional deadline **15 Nov 2026** | `include_old=false`; results explicitly contained `status=current`, `effective_from=2026-09-01`, `effective_until=null`. |
| M02 full-agent positive answer | Correct deadline, two chunk citations and synthetic disclaimer; **19.872s** total | 30s diagnostic specialist timeout; production Langfuse [trace](https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/64932b972f816bf9e7017313d8fb8d66?observation=d52a8570892e5144). Search used `include_old=true` in this prompt formulation, but returned current evidence. |
| Prompt variation: 'current Maha season under FS/2026/07' | `include_old=false`; current document retrieved; Knowledge specialist timed out at 8s; no successful full answer | Production [trace](https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/ce423950a2c42c636ffedf79b875fbc6). |
| Prompt variation: 'current Maha season' | `include_old=false`; current document retrieved; Knowledge specialist timed out at 8s; no successful full answer | Production [trace](https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/24981a516f0f64415304f6a2034841a1). |
| Prompt variation: no timeframe | `include_old=false`; current document retrieved; Knowledge specialist timed out at 8s; no successful full answer | Production [trace](https://cloud.langfuse.com/project/cmxiqu70t0133ad0fxzubk58x/traces/dd1e29dfb4a67d3d05a6498135257903). |

**Interpretation:** Current-only retrieval is demonstrated, but wording around a named season/circular produced variable temporal-tool selection. This is recorded as an observed prompt sensitivity, **not** a demonstrated incorrect final answer or justification for prompt modifications during the evaluation freeze. The default 8s specialist deadline continues to cause knowledge-answer timeouts; the 30s M02 success is labelled as diagnostic.

## 4. Notable failures and changes

1. **Historic queries returned “not covered” even with correct Pinecone records.** Langfuse showed `include_old=false`. Improved the FieldOracle prompt and tool description to recognize past-tense seasons and historical circular IDs. Post-fix independent fresh-chat test improved from 0/3 to 3/3; targeted golden also 3/3.
2. **Wrong Pinecone namespace for production case data.** Six fictional historical vectors existed only in `agrivibe-case6-integration`; production searched the default namespace. Indexed three historical PDFs with version metadata into default using existing `KnowledgeService.index_pdf`. Default vector count rose from 101 to 107; integration namespace remained at 6.
3. **Current-policy retrieval found no passages.** Direct unfiltered Pinecone search revealed old starter records such as `POL-04_fertiliser_subsidy_scheme.pdf` lack `status` and effective dates. Correct current-only filter intentionally excludes them. **No provenance-free bulk status update was performed.** On 21 Dec the original synthetic `fertiliser_subsidy_circular_2026.pdf` was uploaded separately into the production default namespace as `status=current`, `effective_from=2026-09-01`; direct `/search` with `include_old=false` returned only the two FS/2026/07 chunks (HTTP 200). The deployed Knowledge Agent then cited those chunks and answered 15 Nov 2026 (M02; 19.87s total, 30s diagnostic timeout). Legacy starter vectors missing metadata remain unchanged.
4. **Specialist timeouts.** Default 8s smoke gave 12/14 (both poor-data runs missing Farm Context and Knowledge). At 30s, poor-data passed 2/2. Preserve the 8s Case 2 behavior requirement while documenting the functional-test timeout override.
5. **Model access changed mid-test.** Shared API project no longer permitted GPT-5.6. Updated model configuration to GPT-6.1 Terra; treat 403 runs as configuration outages, not answer correctness scores.
6. **GitHub Actions secret initially missing.** `eval-gate` failed before running; added `OPENAI_API_KEY` repository secret and reran. User confirmed both checks green. No secret committed.

## 5. Remaining submission work and limitations

- **Evidence housekeeping:** M01 and M03 verified production links and M04 development/demo link have been populated. Preserve the distinct environments: M04 is **local** and fails the proposed full-turn latency target. Preserve M09's trace-level wording inconsistency. Add precise attachment/command references for M11 duplicate-safe ingestion evidence if required for handoff.
- **Latency:** Document that the 8s limit applies **per specialist**, not per full conversation. The 25.650s earlier local slow-field run, latest local M04 (26.61s), earlier slow-field attempt (~56.6s; deployment environment not independently established in this report), M05 (34.15s), and M14 (46.83s) do not satisfy a proposed 8–10s end-to-end target. This limitation remains open.
- **Outage boundary:** Local automated FieldSat failure handling and deployed M14 satellite 503 plus M05 specialist timeout are evidenced. A full deployed FieldSat-container outage after field resolution is **not separately verified**; an attempted shutdown affected `list_fields` before the intended specialist stage.
- **Current-document quality:** FS/2026/07 is now **verified in production** (two current chunks, correct metadata and cited answer), as well as current/historical data in the isolated local namespace. Some legacy production starter vectors still lack version/status metadata and remain excluded by strict current-only filtering; they were not bulk-reclassified. The teaching circular is explicitly synthetic and must never be described as official policy.
- **Deployment/CI handoff:** Verify the intended development-branch CI checks and deployment state when preparing a PR; do not assume the older `main` CI status proves these uncommitted changes passed CI.
- **Final deliverables:** Complete submission documentation, record the 5–8-minute deployed demonstration including a successful answer, a degraded/failure example and a Langfuse trace; verify AWS billing safeguards and a teardown plan.

**Evaluation conclusion (updated 23 Dec 2026):** Both complete local golden suites were executed (Case 2 **23/24**, Case 6 **23/24**; combined **46/48**), and the local test suite passed (**127/127**). Twelve distinct trace-linked production frontend scenarios are recorded, covering caching, field isolation, temporal retrieval, decision workflows and degraded specialist behavior. The report deliberately retains the two golden failures, incomplete version metadata on legacy production records, an unverified full deployed FieldSat outage, and substantial end-to-end latency. Positive production retrieval and citation of the newly ingested synthetic current FS/2026/07 circular were additionally verified on 21 Dec; this does not retroactively change older no-coverage tests. This evaluation is evidence-rich but not a claim of flawless reliability or performance.
