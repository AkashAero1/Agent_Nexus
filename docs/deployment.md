# Deploying the public demo

The demo runs as **one container**:
- FastAPI serves the API and the built React UI on one port.
- The four MCP servers run in-process.
- SQLite lives on local disk.

Demo data is seeded on every start, so a temporary disk is fine.

| | Render (free) | Hugging Face Spaces (PRO, $9/month) |
|---|---|---|
| Image | `Dockerfile.render` (lite) | `Dockerfile.space` (full) |
| Document search | Gemini embeddings, no reranking | Local all-MiniLM model + cross-encoder reranking |
| Memory used | ~200 MB of 512 MB | ~1.5 GB of 16 GB |
| Sleeps | after 15 min idle; first visit waits ~1 min | after ~48 h idle |

Hugging Face moved Docker Spaces to its paid PRO plan in 2026, so **Render is the free option**.

## What protects the demo (both images)

These defaults are set in the Dockerfile and can be overridden with environment variables on the host:

| Setting | Default | Why |
|---|---|---|
| `DEMO_MODE` | `true` | Visitors land in the app as the demo employee and switch roles in one click |
| `CHAT_LIMIT_PER_MINUTE` | `4` | Per visitor (by IP), so nobody can spam the agent |
| `CHAT_LIMIT_PER_DAY` | `30` | Per visitor |
| `CHAT_LIMIT_GLOBAL_PER_DAY` | `150` | All visitors together. Keeps you inside the Gemini quota; raise it with a paid key |
| `DEMO_RESET_HOURS` | `24` | Clears visitors' chats, uploads and reports; the seeded data stays |
| `ALLOW_REGISTRATION` | `false` | No real accounts on a public demo |
| `MAX_UPLOAD_SIZE_MB` | `5` | Small uploads only |
| `LLM_THINKING_LEVEL` | `minimal` | Fast answers; deeper thinking made replies take 30–90 s on the free tier |

`JWT_SECRET` and `DEMO_PASSWORD` are random on every start unless you set them. Nobody needs them in demo mode.

**Gemini key:** use a separate key for the demo (https://aistudio.google.com/apikey), so visitors can't use up your own quota. The free tier runs out quickly. If you can, enable billing with a small monthly budget in Google Cloud; flash models cost fractions of a cent per question.

## Render (free)

The repo includes `render.yaml`, which describes the whole service.

1. Push the repo to GitHub.
2. Sign in at https://dashboard.render.com with GitHub.
3. Click **New → Blueprint** and select the repository. Render reads `render.yaml`.
4. When asked for **`GOOGLE_API_KEY`**, paste your Gemini key, then click **Apply**.
5. The first build takes about 5–10 minutes. When the logs say `Agent Nexus ready`, open `https://agent-nexus.onrender.com`. If that name is taken, Render shows the actual URL on the service page.

Every push to the repo redeploys automatically. On the free plan the service sleeps after 15 minutes without visitors, and the first visit after that waits about a minute while it wakes. Render's free plan includes 750 instance hours a month, which is enough for one service running all month.

## Hugging Face Spaces (PRO)

1. Subscribe to PRO, then create a Space at https://huggingface.co/new-space with SDK **Docker**, template **Blank**, hardware **CPU basic**.
2. In the Space, open **Settings → Variables and secrets → New secret**, with name `GOOGLE_API_KEY` and your key as the value.
3. Deploy with one command. Git asks for your Hugging Face username and a *write* access token the first time.
   ```powershell
   .\nexusenv\Scripts\python.exe -m scripts.deploy_space <your-username>/agent-nexus
   ```
   The command copies only the deployable files into a clone next to this project and pushes them. Run it again to update.

## Try an image locally

```powershell
docker build -f Dockerfile.render -t agent-nexus-lite .
```
```powershell
docker run --rm -p 10000:10000 -e GOOGLE_API_KEY=$env:GOOGLE_API_KEY agent-nexus-lite
```

Then open http://localhost:10000. Use `Dockerfile.space` and port 7860 for the full image.

## Other hosts

Either image runs anywhere that runs a container: Railway, Fly.io, Google Cloud Run and others. Set `GOOGLE_API_KEY`, give the container 512 MB (lite) or 2 GB (full), and route traffic to `$PORT`.
