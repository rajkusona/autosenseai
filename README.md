# AutoSense AI - Understand Your Vehicle. Predict Problems. Drive Smarter.

A local-first automotive diagnostic assistant. Register vehicles, describe symptoms, enter OBD-II codes and get
**verified reference data** plus **clearly labelled AI hypotheses**, a severity assessment, safety warnings, inspection
steps and a downloadable PDF report. **All AI runs locally through [Ollama](https://ollama.com) (Qwen by default).
No OpenAI / Anthropic / Gemini / Azure or any other paid or cloud AI API is used.**

| Layer | Tech |
|---|---|
| Frontend | React 19 + TypeScript, Vite, Tailwind CSS 4, shadcn/ui-style components (Radix + cva), Lucide icons, Recharts |
| Backend | Python 3.12+ (developed on 3.14), FastAPI, Pydantic v2, SQLAlchemy 2, SQLite, ReportLab (PDF), httpx |
| AI | Ollama, default model `qwen2.5:3b` (configurable), mock mode for tests |
| Tests | Pytest (41) and Vitest + React Testing Library (20) |

## Quick start

Prerequisites: Python 3.12+, Node 20+, and [Ollama](https://ollama.com/download).

**Install Ollama (once per machine):** Ollama runs the local AI model that powers diagnosis and chat.

- **macOS / Windows:** download the app from [ollama.com/download](https://ollama.com/download) and run the installer.
- **Linux:** `curl -fsSL https://ollama.com/install.sh | sh`

Then check it and download the default model (about 2 GB):

```bash
ollama --version
ollama pull qwen2.5:3b
```

Make sure Ollama is up and running before you use the app (it listens on `http://localhost:11434`):

```bash
ollama serve &                                # skip if the Ollama app or service is already running
curl -s http://localhost:11434/api/version    # should print {"version":"..."}
ollama list                                   # should list qwen2.5:3b
```

Without Ollama the app still runs, but AI features show as offline.

Then start the app:

```bash
./run.sh            # first run: venv, deps, DB + sample vehicles, pulls the model, then starts everything
# or step by step:
./run.sh setup
./run.sh start      # UI: http://localhost:5173   API docs: http://localhost:8000/docs
./run.sh test       # backend + frontend tests
```

Manual equivalent:

```bash
cp .env.example .env
ollama serve &                      # skip if Ollama already runs as a service
ollama pull qwen2.5:3b              # any Qwen/other local model: set OLLAMA_MODEL in .env
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m scripts.init_db --seed          # --reset drops and recreates all tables
.venv/bin/uvicorn app.main:app --port 8000
cd ../frontend && npm install && npm run dev
```

Model guidance: `qwen2.5:3b` (~2 GB) is a good default on CPU-only machines (a diagnosis takes ~20-60 s).
With a GPU or more RAM try `qwen2.5:7b`. Chat streams token by token. If Ollama is stopped, the app keeps working: the
UI shows "Local AI offline", diagnostics still return verified reference data, and chat falls back to verified references.

## Configuration (`.env`, see `.env.example`)

| Variable | Default | Purpose |
|---|---|---|
| `LLM_MODE` | `ollama` | `ollama` = real local inference; `mock` = canned output **for automated tests only** (UI/PDF/logs show "MOCK MODE") |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` | `http://localhost:11434` / `qwen2.5:3b` | Local model endpoint and name |
| `OLLAMA_TIMEOUT_SECONDS`, `OLLAMA_TEMPERATURE` | `240`, `0.2` | Inference tuning |
| `DATABASE_URL` | `backend/autosense.db` | SQLite file |
| `CORS_ORIGINS` | localhost:5173 | Allow-list of browser origins |
| `RATE_LIMIT_PER_MINUTE` / `LLM_RATE_LIMIT_PER_MINUTE` | `120` / `20` | Per-IP limits (the LLM endpoints are stricter) |

There are no secrets or API keys. `.env` is git-ignored.

## Login (temporary OTP)

The app opens on a sign-in page: choose **Email** or **Phone**, enter it, then a one-time code. **For now the code is fixed at `1234`** (`OTP_DEV_CODE`);
no email or SMS is sent, and the UI says so. Phone numbers are normalised to digits with an optional leading `+` (7 to 15 digits). After verifying, the API returns a signed token (HMAC, 12 h) that the frontend sends as
`Authorization: Bearer ...`. All `/api/*` routes except `/api/auth/*` and `/api/health` require it, and OTP attempts are limited to 10 per minute per IP.
Any valid-looking email or phone number can sign in, and all signed-in users share the same data (single-user, local app).
Before real use: replace the fixed code with a generated OTP delivered by email/SMS, set a private `AUTH_SECRET`, and scope data per user.

## How the AI stays honest

1. **Verified vs hypothesis.** OBD-II definitions come only from `backend/app/data/obd2_codes.json` (69 generic SAE J2012 codes) and
   troubleshooting knowledge from `knowledge_base.json` (30 articles). The UI, API and PDF keep these under "Verified reference
   information" and keep model output under "AI hypotheses - Unverified".
2. **No invented definitions.** A code missing from the dataset (e.g. manufacturer-specific) is reported as
   `not_in_dataset` with no definition; the prompt tells the model the same. Any LLM hypothesis or summary that mentions an OBD
   code the user did not enter is discarded.
3. **Severity, safety warnings and steps are rule-based**, from dataset ratings and red-flag patterns (brake loss, overheating,
   fire, oil pressure, ...). The LLM cannot change them.
4. **Never a confirmed diagnosis.** LLM confidence is capped at "medium"; every result carries uncertainty text and a disclaimer
   recommending professional inspection (strongly, for high/critical).
5. **No made-up specs.** The prompt forbids torque values, part numbers, intervals and prices. Maintenance intervals are generic
   rules of thumb, labelled as such, with a pointer to the owner's manual.
6. **Retrieval-grounded chat.** Each chat turn retrieves verified entries (codes in the message or earlier turn, matching articles)
   and shows them as "Verified sources" beneath the reply.

## REST API (interactive docs at `/docs`)

| Area | Endpoints |
|---|---|
| Vehicles | `GET/POST /api/vehicles`, `GET/PUT/DELETE /api/vehicles/{id}` |
| Health & maintenance | `GET /api/vehicles/{id}/health`, `GET/POST /api/vehicles/{id}/services`, `DELETE .../services/{sid}` |
| OBD-II | `GET /api/obd/codes?q=&system=&severity=&limit=&offset=`, `GET /api/obd/codes/{code}`, `GET /api/obd/systems` |
| Diagnostics | `POST /api/diagnostics/analyze`, `GET /api/diagnostics?vehicle_id=&severity=`, `GET/DELETE /api/diagnostics/{id}`, `GET /api/diagnostics/{id}/report` (PDF) |
| AI conversations | `POST /api/chat`, `POST /api/chat/stream` (SSE: `meta`, `token`, `done`), `GET /api/conversations`, `GET/DELETE /api/conversations/{id}` |
| Auth | `POST /api/auth/request-otp` and `verify-otp` (body: `identifier` = email or phone; verify returns a token), `GET /api/auth/me` |
| Dashboard / system | `GET /api/dashboard`, `GET /api/health` (includes Ollama status) |

Errors use one shape: `{"error": "...", "detail": ...}` (422 validation, 404, 429 with `Retry-After`, 500 without internals).
Requests are logged with a request id. Inputs are validated by Pydantic (year range, enums, OBD-II format `^[PBCU][0-3][0-9A-F]{3}$`, length limits).

## Project structure

```
autosense-ai/
├── run.sh  .env.example  README.md
├── backend/
│   ├── app/
│   │   ├── main.py  config.py  database.py  models.py  schemas.py  errors.py  middleware.py
│   │   ├── routers/    vehicles, obd, diagnostics, chat, dashboard
│   │   ├── services/   llm (Ollama + mock), knowledge (retrieval), diagnostic_engine,
│   │   │               chat_service, health (maintenance/recurring), pdf_report
│   │   └── data/       obd2_codes.json, knowledge_base.json, sample_vehicles.json
│   ├── scripts/init_db.py      tests/ (pytest)      requirements.txt
└── frontend/
    └── src/  pages/ components/ (ui/ = shadcn-style primitives) lib/ (api, types) test/ (vitest)
```

## Five-minute demo script

1. **Dashboard** (30 s): stat tiles, severity chart, trend, reminders, and the "Local AI: qwen2.5:3b" badge.
2. **Vehicles** (30 s): sample fleet; add one (note validation); open **Health & maintenance**, log a service.
3. **Diagnose** (2 min): pick the Corolla, codes `P0301, P0171`, symptoms "shakes at idle, check engine light flashing". Show the
   safety banner, the *Verified* vs *AI hypotheses (Unverified)* panels, and add a made-up code (`P3999`) to show it is **not** invented.
   Download the PDF.
4. **OBD-II Explorer** (30 s): search "coolant", open `P0217`.
5. **AI Mechanic** (1 min): "What does P0420 mean?", then the follow-up "Is it safe to keep driving?" (context is kept; verified sources shown).
6. **History** (30 s): filter by severity; run a second misfire diagnosis to show **Recurring problems** on the vehicle page.
   Optional: stop Ollama to show graceful degradation.

## Tests

```bash
cd backend && .venv/bin/python -m pytest -q          # 41 tests, run in LLM_MODE=mock with an isolated temp DB
cd frontend && npm test                               # 20 tests (Vitest + React Testing Library)
```

Backend tests cover CRUD and validation, OBD lookup and "no invented codes", retrieval, red-flag severity, Ollama-unavailable and
malformed/hallucinated LLM output handling, chat context and fallback, SSE streaming, PDF generation (including markup in user text),
maintenance and recurring-problem logic, rate limiting and CORS.

## Limitations

- The OBD-II dataset is a curated subset (generic codes only); it is not exhaustive. Extend `obd2_codes.json` to add codes.
- Maintenance intervals are generic guidance, not manufacturer schedules. The health score is indicative, not a mechanical assessment.
- Small local models can be wrong or verbose; that is why they only produce labelled hypotheses. No authentication is included
  (single-user, local deployment); the rate limiter is in-memory and per process.
