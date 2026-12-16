# AgriVibe deployment guide — AWS EC2 + Docker Compose

## Prerequisites and safety

- An Ubuntu 24.04 EC2 instance (a `t3.small` was used in the reported deployment) with sufficient disk space and Docker Engine + Compose installed.
- Git access to the fork `https://github.com/IsharaUmayangana/agrivibes`.
- OpenAI, Pinecone, Copernicus and Langfuse credentials. Keep them only in server `.env`; do not paste them into the repository, CI logs or screenshots.
- AWS security group: inbound TCP **7860** from the intended demo audience and TCP **22** from the administrator's current public IP `/32`. Do **not** publish backend 8000 or FieldSat 8001. Check address changes when EC2 stops/starts.
- AWS budget alert; key spending limit must be verified in the appropriate key/provider account (not just assumed). Keep deployment until viva; shut down and remove public exposure afterwards.

## Build from scratch

On Ubuntu (once Docker and Git are installed, `docker compose version` succeeds):

```bash
git clone https://github.com/IsharaUmayangana/agrivibes.git
cd agrivibes
git switch main
# Create .env with the private values below, e.g. nano .env
chmod 600 .env
sudo docker compose up -d --build
sudo docker compose ps
```

Minimum `.env` setting names (values intentionally omitted):

```dotenv
OPENAI_API_KEY=
PINECONE_API_KEY=
COPERNICUS_CLIENT_ID=
COPERNICUS_CLIENT_SECRET=
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_BASE_URL=https://cloud.langfuse.com
LANGFUSE_ENVIRONMENT=production
CHAT_MODEL=openai:gpt-6.1-terra
JUDGE_MODEL=openai:gpt-6.1-terra
SPECIALIST_TIMEOUT_S=30
TOOL_CACHE_TTL_S=60
MODERATION=true
FRONTEND_PORT=7860
```

Use `SPECIALIST_TIMEOUT_S=8` for the **Case 2 slow-tool acceptance exercise**, separately from the normal production demo (30s). Code default remains 8. Confirm permitted model names before deploying; API provider permissions change.

The Compose network configures `FIELDSAT_URL=http://fieldsat:8001/mcp` and serves only `http://<EC2_PUBLIC_IP>:7860` externally. `AGRIVIBE_TIMEOUT=180` is configured for the frontend. Do not configure development reload in production.

## Provision the knowledge index

- The app uses Pinecone index `fieldoracle`, AWS `us-east-1`, 1536-dimensional `text-embedding-3-small` vectors by default. Ensure the index and embedding model are compatible.
- Upload relevant curated PDFs through `POST /documents`, including `status`, `effective_from` and (if known) `effective_until`. The backend endpoint validates version metadata and generates stable IDs.
- For Case 6, `corpus_extra/metadata.json` lists three synthetic superseded documents. Previously, two chunks per PDF were safely indexed into the **default** production namespace, yielding six versioned historical vectors. The isolated integration script instead targets `agrivibe-case6-integration` and should **not** be used as a production ingest command.
- Current-only searches filter `status=current`. Legacy starter PDFs without version fields will not be retrieved. Migrate only after establishing genuine document currency and dates; never mark old or unverified data current simply to fill an evaluation gap.

## Health checks and verification

```bash
cd ~/agrivibes
sudo docker compose ps
sudo docker compose logs --tail=60 backend
sudo docker compose logs --tail=30 fieldsat
sudo docker compose logs --tail=30 frontend
sudo docker compose exec -T backend python - <<'PY'
from agrivibe.config import Settings
s=Settings()
print('chat:',s.chat_model,'judge:',s.judge_model,'timeout:',s.specialist_timeout_s)
PY
```

Open `http://<EC2_PUBLIC_IP>:7860` in a browser; ask a field-state question and a historical-policy question; verify production-tagged traces appear in Langfuse. Verify the current source evidence rather than assuming every source is version-tagged.

## Deploy new merged code

```bash
cd ~/agrivibes
git switch main
git pull --ff-only origin main
sudo docker compose up -d --build --no-deps backend
sudo docker compose ps
```

Recreate backend after changing `.env`:

```bash
sudo docker compose up -d --no-deps --force-recreate backend
```

The frontend and FieldSat can stay running during a backend-only rebuild. Record the new trace and verify the service has recovered.

## Failure troubleshooting

- OpenAI `403 model_not_found`: confirm available models with the API key and update `CHAT_MODEL` and `JUDGE_MODEL` (both `.env` and source defaults if necessary).
- OpenAI quota/429: check course-provider access and quota, do not repeatedly retry unlimited calls.
- Historical “not covered”: confirm namespace and search arguments `include_old=true`, appropriate `as_of`.
- Current “not covered”: check Pinecone vector metadata `status=current`; legacy uploads may lack it.
- Timeout: verify `SPECIALIST_TIMEOUT_S` is set deliberately and `missing` discloses unavailable specialists. Time to complete the entire turn may exceed a single specialist timeout.
- SSH timeout after restart: EC2 public IP and administrator's public IP may have changed; update security group SSH `/32` accurately.
- Never expose backend 8000, FieldSat 8001, Pinecone keys, or `.env` content.

## Cost and teardown

An AWS budget alert was configured for this deployment; **verify** an actual usage/spending limit for the OpenAI key. Watch token use and EC2 uptime. After the viva and once no longer required:

```bash
cd ~/agrivibes
sudo docker compose down
```

Then stop or terminate the EC2 instance, close its security-group rules and remove credentials as appropriate. `docker compose down` alone **does not** stop EC2 billing; an EC2 instance must separately be stopped/terminated (storage and other resources may still incur charges).
