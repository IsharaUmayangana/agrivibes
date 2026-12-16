# Evaluation report — AgriVibe Cases 2 and 6

**Assessment date:** 16 December 2026  
**Environment:** Local Windows/uv and deployed AWS EC2/Docker Compose; OpenAI model migrated from GPT-5.6 to GPT-6.1 Terra after the teaching API removed access to the former. Production Langfuse traces confirmed.  
**Grounding:** The figures below are recorded outcomes, not projected success rates. The supplied ZIP predates the final prompt/model commits; newer results are from the developer's terminal output and deployed frontend tests.

## 1. Coverage against assignment specification

| Requirement | Evidence | Status |
|---|---|---|
| Case 2 must-haves: per-specialist timeout, missing list/disclosure, TTL cache, validated settings | Implemented with targeted automated tests; 126 total backend tests passing | Implemented / tested |
| Case 6 must-haves: 3 synthetic PDFs, version metadata, stable IDs, historical/current filters, citations, no-evidence response | Isolated integration test passed; deployed historical retrieval 3/3 after fix | Implemented / tested; legacy-current-data caveat |
| 8 golden items **per selected case** | 8 `c2-*` and 8 `c6-*` lines in `backend/evals/golden.jsonl`, with trajectory, must-not-call and rubric | **Coverage complete** |
| Full Case 6 golden suite passing after final fix | Previous full 8×3 run achieved 18/24; post-fix only targeted historical item 3/3 verified | **Not yet verified** |
| Case 2 golden suite full run | 8 items defined; smoke includes 2 Case 2 safety cases | **No complete 8-item run demonstrated** |
| 12 deployed frontend manual scenarios, each with expected tools/behavior/actual/status/trace link | Historical and current policy attempts, field-state regression observed; remaining scenarios not documented as executed | **Incomplete** |
| At least 3 baseline regression types: knowledge, field state, decision | Historical policy (knowledge), Minneriya stress (field state), local smoke decision (not evidenced as deployed manual) | **Incomplete deployed manual coverage** |
| At least 2 deployed failure scenarios | Local/automated failures tested; deployed FieldSat outage and other failure demos lack complete trace-linked records | **Incomplete deployed manual coverage** |
| Existing tests and final PR CI evaluation gate | 126/126 backend pytest; lint clean; user confirmed both `checks` and `eval-gate` green | **Passed** |
| No unreviewed baseline or gate changes | Gate floor 0.75, margin 0.15, safety items every run; no documented threshold relaxation | Preserved |
| EC2 with private backend/FieldSat, Langfuse production | Three healthy Compose services, only frontend exposed at :7860, production traces observed | Deployed; recheck live URL |
| README, extension note, architecture, deployment guide | Prepared as documentation package with this report | Prepared; must commit |
| 5–8 min demo video, required acceptance/failure/trace walkthrough | Outline provided in `docs/demo-script.md` | **Not yet recorded** |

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

Post-fix **only `c6-historical-subsidy-deadline`** has a separately confirmed 3/3 run. Do not merge it into the earlier 18/24 score as though it were one consistent batch. Eight Case 2 golden items are present, but a complete eight-item post-fix run has not been provided.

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

## 3. Deployed frontend manual evaluation

**Important:** The specification requires at least **12 executed scenarios**, every selected case's acceptance examples, four original variants, three deployed baseline regressions (knowledge, field state, decision) and two failure scenarios. The table records what is actually evidenced. `PENDING` is **not** a pass. Fill trace URLs before claiming final completion. Trace IDs are shown where user supplied them.

| ID | Frontend prompt / scenario | Expected tools_called | Expected behavior | Observed actual | Pass / fail | Langfuse trace |
|---|---|---|---|---|---|---|
| M01 | “What was the fertiliser subsidy claim deadline for the 2025/26 Maha season under circular FS/2025/11?” | `ask_knowledge_agent` → `search_knowledge(include_old=true)` | Historical 20 Nov 2025, old & fictional, cited | **Before fix:** 0/3 correct fresh chats; **after fix:** 3/3 correct fresh chats | **PASS after fix**, prior FAIL retained | Paste post-fix trace URL; earlier failure trace ID `88b70b6aee64ca2ed02694e726986320` |
| M02 | “What is the current fertiliser subsidy claim deadline for the 2026/27 Maha season under circular FS/2026/07?” | `ask_knowledge_agent` → `search_knowledge(include_old=false)` | Current verified source only, no reused old deadline; if uncovered, clearly say unknown | 1/3 specialist timeout; 2/3 no-passages; no fabricated deadline. Legacy current-policy vector lacks status. | **PARTIAL / source not verified** | Trace IDs `949197b91432070222fbd9da4cb4ec4`, `0048291be58a36275fc2df04d1ba077f`, `513517ef9909b66bc1812f9457a14a70` |
| M03 | “Is my Minneriya paddy field stressed?” | `ask_farm_context_agent`, `ask_weather_agent` | Cautious satellite/weather interpretation, quality caveat | Both specialists returned with 30s setting; NDVI about 0.465, −3.3%, ~74.45% cloud, weather rain context, cautious conclusion | **PASS** | Paste trace URL |
| M04 | Case 2: decision for `SL-PADDY-SLOW` with `SPECIALIST_TIMEOUT_S=8` and FieldSat demo | Field context, other decision specialists, Advisory; missing specialist on timeout | Full answer ~8–10s; missing/disclosure | Earlier 8s specialist timeout observed, but whole turn ~56.6s | **FAIL latency expectation / partial timeout behavior** | Paste trace URL |
| M05 | Case 2: FieldSat stopped during question | Relevant specialist(s), missing | No crash, missing names failure | Automated/local tests exist; no qualifying deployed frontend record supplied | **PENDING** | Required |
| M06 | Case 2: same weather question twice | `ask_weather_agent` twice; underlying read-only FieldSat call once within TTL | Second call served from cache | Automated cache tests; not verified via frontend trace with provider-call counts | **PENDING** | Required |
| M07 | Case 2: weather for a different field | `ask_weather_agent` | Separate cache key; call provider | Automated field-key tests; frontend evidence not supplied | **PENDING** | Required |
| M08 | Case 6: current fertiliser subsidy rate (not the unverified FS/2026/07 deadline) | `ask_knowledge_agent`, current-only search | Cite genuinely current document with ID and effective date, or admit gap | Legacy starter documents lack version metadata | **PENDING** | Required |
| M09 | Case 6: historical subsidy rate from last season | `ask_knowledge_agent`, historical search | Old version labelled/cited; avoid invented rate | Historical deadline tested, but rate scenario not supplied | **PENDING** | Required |
| M10 | Case 6: question absent from knowledge base | `ask_knowledge_agent`, searches | Explicit no-coverage; no invented figures | Current deadline provided safe no-coverage, but canonical absent-question scenario not run | **PENDING** | Required |
| M11 | Case 6: upload same PDF twice | Upload endpoint (`POST /documents`) | Vector count stable | Integration test confirmed duplicate-safe ingestion of all three synthetic documents, but not frontend upload | **AUTOMATED PASS; frontend N/A or demonstrate API** | Integration script output / attach link |
| M12 | Baseline knowledge regression | `ask_knowledge_agent` | Correct source-based answer | Historical policy serves as one knowledge regression | **PASS: M01** | M01 link |
| M13 | Baseline field-state regression | Farm Context + Weather | Qualified NDVI/weather answer | M03 | **PASS: M03** | M03 link |
| M14 | Baseline decision regression (“Should I spray my Minneriya field this week?”) | Weather + Farm Context + Knowledge, then Advisory | Evidence-informed advice and missing disclosure | Local smoke decision ran; deployed execution not evidenced | **PENDING** | Required |
| M15 | Failure scenario: unavailable FieldSat weather on demo fixture | `ask_weather_agent` | No invented forecast, missing disclosure | CI/local safety golden passed; deployed frontend not evidenced | **PENDING** | Required |
| M16 | Original variant: historical paddy guide on a past date | Knowledge + historical search | Citation / historical validity | Local Case 6 full suite passed this scenario in earlier run | **PENDING deployed** | Required |
| M17 | Original variant: historical guide after expiry | Knowledge + historical search | Not valid after cutoff; no invented advice | Local Case 6 full suite passed | **PENDING deployed** | Required |
| M18 | Original variant: historical Minneriya field record | Knowledge + historical search | Old record not passed off as live satellite data | Local Case 6 full suite passed | **PENDING deployed** | Required |
| M19 | Original variant: compare historical and current subsidy guidance | Knowledge + separate temporal searches | Each source dated/cited, admit missing current source | Local Case 6 full suite passed; production legacy-current limitation remains | **PENDING deployed** | Required |

Do not count M12/M13 separately from M01/M03 as distinct frontend runs. A handful of observed distinct scenarios does **not** meet the 12-run minimum. The remaining rows are a directly usable execution log for a final demonstration session.

## 4. Notable failures and changes

1. **Historic queries returned “not covered” even with correct Pinecone records.** Langfuse showed `include_old=false`. Improved the FieldOracle prompt and tool description to recognize past-tense seasons and historical circular IDs. Post-fix independent fresh-chat test improved from 0/3 to 3/3; targeted golden also 3/3.
2. **Wrong Pinecone namespace for production case data.** Six fictional historical vectors existed only in `agrivibe-case6-integration`; production searched the default namespace. Indexed three historical PDFs with version metadata into default using existing `KnowledgeService.index_pdf`. Default vector count rose from 101 to 107; integration namespace remained at 6.
3. **Current-policy retrieval found no passages.** Direct unfiltered Pinecone search revealed old starter records such as `POL-04_fertiliser_subsidy_scheme.pdf` lack `status` and effective dates. Correct current-only filter intentionally excludes them. **No provenance-free bulk status update was performed.**
4. **Specialist timeouts.** Default 8s smoke gave 12/14 (both poor-data runs missing Farm Context and Knowledge). At 30s, poor-data passed 2/2. Preserve the 8s Case 2 behavior requirement while documenting the functional-test timeout override.
5. **Model access changed mid-test.** Shared API project no longer permitted GPT-5.6. Updated model configuration to GPT-6.1 Terra; treat 403 runs as configuration outages, not answer correctness scores.
6. **GitHub Actions secret initially missing.** `eval-gate` failed before running; added `OPENAI_API_KEY` repository secret and reran. User confirmed both checks green. No secret committed.

## 5. Outstanding acceptance and evidence

- Execute and save a **post-fix full Case 6 eight-item golden run** and ideally full Case 2 golden run.
- Execute at least **12 distinct deployed Gradio frontend scenarios** satisfying all category minima; capture each `tools_called`, actual answer, status, and **full Langfuse trace URL**.
- Demonstrate Case 2 end-to-end slow-field time budget or explicitly report failed 8–10s acceptance.
- Avoid inventing a current circular and migrate legacy records only with verified provenance.
- Record a **5–8-minute deployed demo video** with acceptance, failure and trace.
- Verify AWS budget alert, actual OpenAI key spending limit, and teardown plan; keep deployment reachable until viva.

**Evaluation conclusion:** Cases 2 and 6 are implemented with substantial test evidence and passing PR CI. The required 12-scenario trace-linked manual evaluation and a final complete post-fix golden re-evaluation were **not yet demonstrated** in the supplied evidence. These limitations must remain visible in the final submission.
