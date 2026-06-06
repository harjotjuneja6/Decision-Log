# DecisionLog

An AI-powered tool that monitors team conversations, predicts when a decision has been made, drafts a structured record, and lets a human accept or reject it. Accepted decisions become searchable institutional memory; re-debates surface what was already decided.

---

## Problem

Teams make important decisions in Slack and chat, but those choices are rarely captured in a structured way. Months later, the same debates happen again because nobody remembers what was agreed or why.

## Solution

DecisionLog watches the conversation in real time:

1. **Detect** — Is the team reaching a decision?
2. **Predict** — Draft a structured record (decision, context, alternatives, rationale, owner, tags)
3. **Accept or reject** — Human confirms or dismisses the AI prediction
4. **Surface** — If the team re-debates a settled topic, show the prior decision
5. **Search** — Query the decision history in natural language

---

## Frameworks & Libraries

| Layer | Technology |
|---|---|
| Backend | Python 3.11 + FastAPI + SQLAlchemy |
| Database | SQLite (zero setup) |
| LLM | Provider-agnostic — OpenAI, Anthropic, Groq, Ollama, or any OpenAI-compatible API |
| Frontend | Vanilla HTML + CSS + JavaScript (no build step) |

---

## Project Structure

```
decisionlog/
├── backend/
│   ├── main.py              # FastAPI app — all routes
│   ├── models.py            # SQLAlchemy models: Channel, Decision
│   ├── database.py          # SQLite setup
│   ├── schemas.py           # Pydantic request/response schemas
│   ├── seed.py              # Seeds 32 sample decisions into the DB
│   ├── test_services.py     # Automated smoke tests (27 checks)
│   ├── llm/
│   │   ├── base.py          # Abstract LLMProvider interface
│   │   ├── openai_provider.py   # OpenAI / Groq / Ollama / Azure
│   │   ├── anthropic_provider.py # Anthropic Claude
│   │   └── factory.py       # Loads provider from .env
│   └── services/
│       ├── detector.py      # Decision detection (complete)
│       ├── drafter.py       # Structured draft extraction (complete)
│       ├── search.py        # Natural language search (complete)
│       ├── surfacing.py     # Prior decision surfacing (complete)
│       └── llm_utils.py     # Shared conversation formatting + JSON parsing
├── frontend/
│   ├── index.html           # Full UI
│   ├── styles.css           # Styles
│   └── app.js               # API wiring + chat simulator
├── data/
│   └── conversations.json   # 12 sample Slack-style conversations for testing
├── .env.example
└── start.sh                 # One-command startup
```

---

## How It Works

```
User types message in chat simulator
        ↓
POST /channels/{id}/analyze   ← sends full conversation so far
        ↓
  services/detector.py        ← is a decision being made?
        ↓ (if detected, confidence ≥ 0.75)
  services/drafter.py         ← extract structured decision record
        ↓
  Decision saved to SQLite as "draft"
        ↓ (in parallel)
  services/surfacing.py       ← has this topic already been decided?
        ↓
Frontend shows capture card → user accepts (confirm) or rejects (dismiss)
        ↓
POST /decisions/{id}/confirm  or  POST /decisions/{id}/dismiss
        ↓
Confirmed decisions appear in the decision log

User types search query
        ↓
GET /channels/{id}/search?q=...
        ↓
  services/search.py          ← rank decisions by relevance
        ↓
Ranked results rendered in decision log
```

---

## Setup

### 1. Configure your LLM provider

```bash
cp .env.example backend/.env
# Edit backend/.env
```

**Ollama (local, tested with this project):**

```env
LLM_PROVIDER=ollama
LLM_MODEL=gemma4:e4b
```

Requires [Ollama](https://ollama.com) running locally (desktop app or `ollama serve`). API at `http://localhost:11434`.

**Other supported providers:**

| Provider | LLM_PROVIDER | Key env var |
|---|---|---|
| OpenAI | `openai` | `OPENAI_API_KEY` |
| Anthropic | `anthropic` | `ANTHROPIC_API_KEY` |
| Groq | `openai` | `OPENAI_API_KEY` + `OPENAI_BASE_URL=https://api.groq.com/openai/v1` |
| Ollama | `ollama` | No API key needed |

### 2. Start everything

```bash
./start.sh
```

This installs dependencies, seeds the database, symlinks sample conversations into the frontend, and starts both servers:

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API docs: http://localhost:8000/docs

Or start manually:

```bash
# Terminal 1 — backend
cd backend
python3 -m pip install -r requirements.txt
python3 seed.py          # run once to load 32 sample decisions
python3 -m uvicorn main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend
python3 -m http.server 3000
```

---

## Implementation

All four AI services are implemented in `backend/services/`.

### Detection — `services/detector.py`

Analyses a conversation and decides if a decision is being made.

- Input: list of `{author, content}` message dicts + LLM provider
- Output: `DetectionResult(detected: bool, confidence: float, reasoning: str)`
- Uses LLM JSON classification with heuristic overrides for exploratory debates (no final agreement) and bug triage (volunteered next steps without a settled choice)
- Drafting only fires when `detected=true` and confidence ≥ `DETECTION_THRESHOLD` (default 0.75)

### Drafting — `services/drafter.py`

Extracts a structured decision record from the conversation.

- Output: `DecisionDraft` with `decision_text`, `context`, `alternatives`, `rationale`, `owner`, `tags`
- LLM JSON extraction with field defaults for missing values

### Search — `services/search.py`

Searches confirmed decisions using natural language.

- Keyword pre-filter + LLM ranking (Option B from starter kit)
- Weighted scoring with keyword fallback when LLM ranking fails

### Surfacing — `services/surfacing.py`

Proactively detects if the current conversation is re-treading a settled topic.

- Keyword-first matching for reliability with local Ollama
- LLM fallback for topic extraction and relevance scoring
- Stricter threshold (~0.82) than search to avoid false positives
- Suppresses surfacing during standups and when a perfect single-term match would be misleading

### Shared utilities — `services/llm_utils.py`

- `format_conversation()` — formats messages for LLM prompts
- `parse_llm_json()` — strips markdown fences and parses JSON responses

---

## Testing

### Automated tests

```bash
cd backend
python3 test_services.py
```

Runs 27 checks against `data/conversations.json` (12 detection + 12 surfacing + 3 search + draft smoke test). Requires Ollama running with the configured model.

### Manual demo script

| Sample | What to expect |
|---|---|
| **conv_01** (Database choice) | Capture modal appears → accept → decision appears in log; surfacing may also show |
| **conv_05** (Re-debate microservices) | Yellow surfacing banner only — no capture modal |
| **conv_09** (Standup) | "No decision detected" |
| **Search:** "why did we choose PostgreSQL?" | Returns relevant seeded decision |
| **Search:** "what did we decide about authentication?" | Returns JWT/auth decision |
| **Search:** "what's our deployment strategy?" | Returns deployment-related decisions |

**How to test in the UI:**

1. Select a channel (e.g. `engineering-general`)
2. Pick a sample from the dropdown → **Load**
3. Type any message and press **Send** to trigger analysis
4. For search, type a natural language query in the search bar

**False-positive prevention:** Load conversations 9–12 (standups, bug reports, casual chat) — these should NOT trigger detection.

---

## Key Files

| File | Description |
|---|---|
| `backend/main.py` | Full API — orchestrates detection, drafting, surfacing, search |
| `backend/test_services.py` | Automated smoke tests (27 checks) |
| `backend/services/llm_utils.py` | Shared conversation formatting and JSON parsing |
| `backend/llm/factory.py` | `get_llm()` — returns the configured provider |
| `data/conversations.json` | 12 sample conversations with `expected` outcomes labelled |
| `start.sh` | One-command startup + sample data symlinks for frontend |
