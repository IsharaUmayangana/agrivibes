# Final submission checks

- [x] Two chosen cases implemented: Case 2 + Case 6.
- [x] Eight golden items per case exist (eight `c2-*`, eight `c6-*`).
- [x] Backend pytest 126/126 and lint passed.
- [x] GitHub user reported two green PR checks (`checks`, `eval-gate`).
- [x] Case 6 historical synthetic PDFs, metadata, reupload idempotency, retrieval verified.
- [x] Deployed EC2 three-service Compose and Langfuse production traces observed.
- [ ] Run complete **post-fix** Case 6 golden evaluation, save result in `docs/evaluation.md`.
- [ ] Run/review all Case 2 golden items (the full eight-item suite is not evidenced).
- [ ] Complete 12 distinct deployed manual tests, matching specification category quotas, and attach full trace URLs (see `docs/evaluation.md`).
- [ ] Test/demo Case 2 full-request 8–10-second slow fixture; record actual timing honestly.
- [ ] Resolve or disclose current-only legacy metadata gap (unverified 2026/27 deadline cannot be asserted).
- [ ] Record 5–8-minute deployed video with acceptance, failure and Langfuse trace.
- [ ] Commit these documentation files and merge PR into `main`.
- [ ] Check final EC2 frontend URL after any restart; update final submission with **live** URL.
- [ ] Verify actual OpenAI key spending cap, AWS budget alert and later teardown plan.
- [ ] Submit fork URL and deployed frontend URL; keep deployment running through viva.
