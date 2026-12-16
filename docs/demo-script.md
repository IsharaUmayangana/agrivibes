# Demo video outline (target 5–8 minutes)

**This is a recording plan, not evidence of a completed video.** Record the live deployed Gradio URL and Langfuse; do not display keys, `.env`, private metadata or credentials.

| Time | Demonstrate | Evidence |
|---|---|---|
| 0:00–0:45 | Name project and chosen Case 2 + Case 6, show production Gradio URL | Deployed EC2 frontend |
| 0:45–1:30 | Diagram: frontend → FastAPI → orchestrator / specialists → FieldSat / Pinecone → Langfuse | `docs/extension.md` |
| 1:30–2:30 | Case 2: specialist timeout, missing/disclosure; explain successful read-only TTL cache and different-field key | Deployed failure trace and automated cache test output. Explicitly disclose any missed 8–10s end-to-end target. |
| 2:30–3:45 | Case 6: ask unhinted “What was the fertiliser subsidy claim deadline for the 2025/26 Maha season under circular FS/2025/11?” | Answer 20 Nov 2025, `old`/fictional disclosure, cited source |
| 3:45–4:45 | Case 6: ask for current subsidy deadline and show safe no-evidence behavior; explain legacy metadata gap. Alternatively show a valid current version if verified | Langfuse `include_old=false`; do not invent current circular date |
| 4:45–5:45 | One baseline field-state regression (“Is my Minneriya field stressed?”) and a failure scenario | Source quality caveat / missing specialist |
| 5:45–6:45 | Langfuse production trace: show tool arguments, citations and/or missing status; show green GitHub CI & golden items | Full trace link + `checks` and `eval-gate` |
| 6:45–7:30 | Known limitations, lessons and submission links | Honest short conclusion |

If full videos of every acceptance cannot fit, demonstrate representative acceptance live and use evaluation table + tests for the remainder. Nonetheless the specification also requires at least 12 separately logged deployed frontend scenarios; video alone does not replace that requirement.
