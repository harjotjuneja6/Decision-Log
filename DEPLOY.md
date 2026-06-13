# Deploy DecisionLog on Render (free demo link)

One public URL serves both the UI and API. Uses **Groq** (free tier) instead of local Ollama.

---

## Before you start

1. **Groq API key** (free): https://console.groq.com → API Keys → Create
2. **Render account** (free): https://render.com → Sign up with GitHub
3. **Code on GitHub**: https://github.com/harjotjuneja6/Decision-Log

Push the latest code (including this `DEPLOY.md`, `render.yaml`, and `build.sh`) before deploying.

---

## Step-by-step on Render

### 1. Push latest code

```bash
cd decisionlog
git add .
git commit -m "Add Render deployment config"
git push origin main
```

### 2. Create a Web Service

1. Open https://dashboard.render.com
2. Click **New +** → **Blueprint** (or **Web Service**)
3. Connect **GitHub** → select repo **Decision-Log**
4. If using **Blueprint**: Render reads `render.yaml` automatically → click **Apply**
5. If using **Web Service** manually:
   - **Root Directory**: `backend`
   - **Build Command**: `bash build.sh`
   - **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Instance type**: Free

### 3. Set environment variables

In Render → your service → **Environment**:

| Key | Value |
|-----|--------|
| `LLM_PROVIDER` | `groq` |
| `GROQ_API_KEY` | your Groq key (secret) |
| `LLM_MODEL` | `llama-3.3-70b-versatile` |
| `DATABASE_URL` | `sqlite:///./decisionlog.db` |

Save — Render will redeploy.

### 4. Wait for deploy

- First deploy takes ~3–5 minutes
- **Free tier sleeps** after ~15 min idle — first visit may take **30–60 seconds** to wake up

### 5. Get your demo link

Render gives a URL like:

**https://decisionlog-xxxx.onrender.com**

Use this as your **demo link** in the hackathon form.

- App UI: `https://decisionlog-xxxx.onrender.com`
- API docs: `https://decisionlog-xxxx.onrender.com/docs`
- Health: `https://decisionlog-xxxx.onrender.com/health`

---

## Test the live demo

1. Open your Render URL
2. Select channel **engineering-general**
3. Load sample **conv_01** → Send a message → accept the capture modal
4. Search: `why did we choose PostgreSQL?`

---

## Hackathon form — what to submit

| Field | Value |
|-------|--------|
| **Demo link** | `https://decisionlog-xxxx.onrender.com` |
| **GitHub** | https://github.com/harjotjuneja6/Decision-Log |
| **Video** | Optional Loom/YouTube walkthrough |

---

## Local dev still works

```bash
./start.sh
```

- Frontend: http://localhost:3000 (API calls localhost:8000)
- Ollama in `backend/.env` unchanged for local use

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| **502 / service failed** | Render → Logs — check `GROQ_API_KEY` is set |
| **Slow first load** | Normal on free tier (cold start) |
| **Samples not loading** | Redeploy — `build.sh` creates symlinks |
| **AI errors** | Verify Groq key; check Logs for rate limits |
