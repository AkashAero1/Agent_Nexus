# Deploying the public demo (Hugging Face Spaces)

The demo runs as **one container**:
- FastAPI serves the API and the built React UI on one port.
- The four MCP servers run in-process.
- SQLite lives on local disk.

Demo data is seeded on every start, so the free tier's temporary disk is fine.

Free Hugging Face Spaces give 2 vCPU and 16 GB RAM, which is enough for the local embedding and reranking models. A Space sleeps after about 48 hours without visitors; the next visit wakes it in about a minute.

## What protects the demo

These defaults are set in `Dockerfile.space` and can be overridden in the Space settings:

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

## Steps

1. **Get a Gemini API key** at https://aistudio.google.com/apikey.
   - Use a separate key for the demo, so its usage can't block your own work.
   - Optional: turn on billing and set a monthly budget in Google Cloud. Flash models cost fractions of a cent per question, and the free tier runs out quickly.
2. **Create the Space.**
   - At https://huggingface.co/new-space, choose a name (e.g. `agent-nexus`), SDK **Docker**, template **Blank**, hardware **CPU basic (free)**, visibility **Public**.
3. **Add the key as a secret.**
   - In the Space: **Settings → Variables and secrets → New secret**.
   - Name `GOOGLE_API_KEY`, value: your key.
   - It's encrypted, and visitors can't see it.
4. **Push the code.** You'll need a Hugging Face access token with *write* permission, used as the git password.
   ```powershell
   git clone https://huggingface.co/spaces/<your-username>/agent-nexus ..\agent-nexus-space
   ```
   ```powershell
   .\nexusenv\Scripts\python.exe -m scripts.build_space ..\agent-nexus-space
   ```
   ```powershell
   cd ..\agent-nexus-space; git add -A; git commit -m "Deploy Agent Nexus"; git push
   ```
5. **Wait for the build.** The first build takes about 10 minutes; progress shows in the Space's **Logs** tab. When it says `Agent Nexus ready`, open `https://<your-username>-agent-nexus.hf.space`.

To update later, run steps 4's last two commands again.

## Try the image locally first

```powershell
docker build -f Dockerfile.space -t agent-nexus .
```
```powershell
docker run --rm -p 7860:7860 -e GOOGLE_API_KEY=$env:GOOGLE_API_KEY agent-nexus
```

Then open http://localhost:7860.

## Other hosts

The same image runs anywhere that runs a container: Railway, Fly.io, Render (paid, for the RAM), or Google Cloud Run. Set `GOOGLE_API_KEY`, give the container at least 2 GB of memory, and route traffic to `$PORT`, which defaults to 7860.
