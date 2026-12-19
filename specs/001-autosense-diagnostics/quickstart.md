# Quickstart: AutoSense AI Vehicle Diagnostic Assistant

Runs the app locally and checks each user story end to end. Lists commands and expected results only. The code and
[tasks.md](tasks.md) hold the implementation details.

## Prerequisites

- Python 3.12 or later (`python3 --version`). The app was developed on 3.14.
- Node.js 20 or later with npm (`node -v`, `npm -v`).
- [Ollama](https://ollama.com/download) for AI features. Everything except the AI replies works without it.

**Install Ollama once per machine** (the README has the full steps):

- macOS and Windows: install the app from ollama.com/download.
- Linux: `curl -fsSL https://ollama.com/install.sh | sh`

Then pull the default model (about 2 GB):

```bash
ollama pull qwen2.5:3b
curl -s http://localhost:11434/api/version     # should print {"version":"..."}
```

## 1. Configure

From the repo root:

```bash
cp .env.example .env          # skip if .env already exists
```

No API key is needed. The defaults are `LLM_MODE=ollama`, `OLLAMA_MODEL=qwen2.5:3b`, `OTP_DEV_CODE=1234`. Confirm `.env` is
ignored: `git check-ignore .env` should print `.env`.

## 2. Start the app

**One command (first run sets everything up, then starts both servers):**

```bash
./run.sh
```

**Or step by step:**

```bash
./run.sh setup     # venv, pip install, create the database and seed 5 sample vehicles, npm install, pull the model
./run.sh start     # starts Ollama if needed, the API on port 8000 and the UI on port 5173
```

**Or by hand:**

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m scripts.init_db --seed
.venv/bin/uvicorn app.main:app --port 8000
# in another terminal:
cd frontend && npm install && npm run dev
```

Expected: the UI opens at http://localhost:5173 on a sign-in page. The API docs are at http://localhost:8000/docs. The
health endpoint http://localhost:8000/api/health reports `"status": "ok"` and the AI status.

## 3. Sign in (temporary)

1. Choose **Email**, enter `you@example.com`, and click **Send code**. The screen says no email is sent.
2. Enter `1234` and click **Verify and sign in**.

Or use **Phone** with a number such as `+1 555 123 4567`. Any valid-looking email or phone number works. The code is fixed,
and all signed-in users share the same data (Assumptions in [spec.md](spec.md)).

Command-line equivalent (used by the checks below):

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/verify-otp -H 'Content-Type: application/json' \
  -d '{"identifier":"you@example.com","otp":"1234"}' | python3 -c 'import sys,json; print(json.load(sys.stdin)["token"])')
```

The vehicle IDs in these examples assume a fresh seed: 1 is the 2018 Toyota Corolla, 2 is the 2015 Honda Civic, 3 is the
2016 Volkswagen Golf TDI, 4 is the 2013 Ford Focus, and 5 is the 2021 Tesla Model 3.

## 4. Validate each user story

| Story | Check | Expected |
|---|---|---|
| US1 | In **Diagnose**, pick the Corolla, enter codes `P0301, P0171`, and symptoms "shakes at idle, check engine light flashing". | Result shows severity **high**, a safety banner, verified findings, AI hypotheses under "Unverified", the uncertainty text, the disclaimer, and a PDF link. |
| US1 | Submit with neither symptoms nor codes. | Rejected: at least one symptom or code is needed. |
| US1 | Enter code `P3999` with a symptom. | The code is shown as not in the dataset, with no definition. Severity is at least moderate. |
| US2 | Symptom "the brake pedal goes to the floor". | Severity **critical**; a warning says not to keep driving until a professional has checked the vehicle. |
| US3 | **OBD-II Explorer**: search "coolant", then open `P0217`. | Matching codes are listed; `P0217` shows its causes and inspection steps. |
| US3 | `curl -s "http://localhost:8000/api/obd/codes/P3999" -H "Authorization: Bearer $TOKEN"` | HTTP 404 with a message that no definition is given. |
| US4 | Add a vehicle with year `1970`. | Rejected with a validation error that names `year`. |
| US4 | Log a service for the Civic with an odometer above its current value. | The vehicle's odometer goes up to that value. |
| US4 | Delete a vehicle that has diagnoses. | Its diagnoses and service records are gone. |
| US5 | **AI Mechanic**: ask "What does P0420 mean?", then "Is it safe to keep driving?". | The reply streams in. The second reply refers to the first. Verified sources are listed under the reply. |
| US5 | Stop Ollama (`pkill ollama` or quit the app), then ask again. | The reply is the verified reference text, labelled as the local AI being unavailable. The request does not fail. |
| US6 | **History**: filter by severity; open a diagnosis; download the PDF. | The filter matches only that severity. The PDF is named `autosense-report-<id>.pdf`. |
| US7 | Enter the wrong code (for example `0000`). | Sign-in fails with "Incorrect code". |
| US7 | Call a protected route with no token: `curl -i http://localhost:8000/api/vehicles` | HTTP 401: not signed in or session expired. |
| US8 | After two diagnoses with `P0420` on the Corolla, open **Dashboard** and the vehicle page. | The vehicle shows a recurring problem for `P0420`. Reminders show overdue or due-soon services. |
| Status | With Ollama running, the header shows "Local AI: qwen2.5:3b". With it stopped, "Local AI offline". | The badge matches the state of Ollama. |

Live AI checks need Ollama running and the model pulled. Without Ollama, every other check still works. The
diagnosis and chat fallbacks are the expected results when it is stopped.

## 5. Check the edge cases

| Case | Expected |
|---|---|
| Chat message of 2,001 characters | HTTP 422 with `validation_error`, naming the `message` field and the 2,000 limit. |
| Blank chat message | HTTP 422. Nothing is saved. |
| Diagnosis with 21 codes | HTTP 422. |
| Code `P03` (malformed) | HTTP 422 with the message "not a valid OBD-II code format". |
| 11th sign-in request within a minute from one address | HTTP 429 with a `Retry-After` header. |
| 121st general request within a minute from one address | HTTP 429 with a `Retry-After` header. Not checked by hand here: the 20-per-minute AI limit is also in the code but has no automated test. |
| `GET /api/health` after the limit is reached | Still HTTP 200 (health is not limited). |
| Unknown vehicle in a chat request | HTTP 404 "Vehicle not found". |
| Mock mode (`LLM_MODE=mock`) | Every AI output says MOCK MODE. Use this only for tests. |

## 6. Run the automated tests

```bash
./run.sh test                                   # backend and frontend
cd backend && .venv/bin/python -m pytest -q     # backend
cd frontend && npm test                         # frontend (Vitest)
```

Expected as of 2026-12-19:

- Backend: `50 passed` (about 3 seconds). Runs in mock mode with a temporary database. No model or network is needed.
- Frontend: `Tests 25 passed (25)`.

Both suites use the mock model, so they pass with Ollama stopped. The README's test counts (41 and 20) are out of date. See
[research.md](research.md), open item 3.

## 7. Clean up after testing

The app's database is `backend/autosense.db`, and it is git-ignored. To start again with fresh sample data:

```bash
cd backend && .venv/bin/python -m scripts.init_db --reset --seed    # destroys all data
```
