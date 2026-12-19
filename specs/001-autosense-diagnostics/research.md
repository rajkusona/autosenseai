# Research: AutoSense AI Vehicle Diagnostic Assistant

Each decision records what was chosen, why, and what was rejected. This file was written after the build, so it
records the decisions the code already makes. Backend versions are pinned in `backend/requirements.txt`. Frontend
versions are caret ranges in `frontend/package.json`. Both are as of 2026-12-19.

## 1. Backend framework and persistence

- **Decision**: FastAPI with Pydantic v2 models, SQLAlchemy 2 ORM, SQLite file database, and uvicorn. Python 3.12 or later.
- **Rationale**: Pydantic request models are the single source of validation (ranges, enums, the OBD-II pattern, length
  limits) and of the API contract (`/docs`, and the generated contract in `contracts/`). SQLite needs no server, which fits a
  local-first app. `PRAGMA foreign_keys=ON` makes the cascade rules (vehicle to diagnoses and services) hold.
- **Alternatives considered**: Flask (manual validation and no generated contract); Django (heavier, with an ORM and admin
  this app does not need); PostgreSQL (the right choice for multi-user use, deferred, see section 13).

## 2. Local AI runtime

- **Decision**: Ollama over its HTTP API (`/api/chat` and `/api/tags`), called with `httpx`. Default model `qwen2.5:3b`
  (about 2 GB); `qwen2.5:7b` is suggested with a GPU or more RAM. Temperature 0.2, timeout 240 s, connect timeout 3 s.
- **Rationale**: The product rule is that all inference is local and no paid or cloud AI API is used (README). Ollama
  runs on CPU, has no API key, and can switch models with one setting. The `httpx` client is already needed for the
  health check, so no SDK is added.
- **Alternatives considered**: Cloud APIs (ruled out by the product rule). In-process runtimes such as llama.cpp bindings or
  Transformers (more packaging work, and no model management). The Ollama Python SDK (one more dependency for calls that
  `httpx` already makes).

## 3. Structured AI output

- **Decision**: The diagnosis request sets Ollama's `format` to `"json"`. The reply is parsed as JSON, and if that fails the
  first `{...}` block is taken from the text. Every field is then sanitized: at most 4 hypotheses; confidence limited to
  low or medium; any summary or hypothesis that cites an OBD-II code the user did not enter is dropped; text is truncated.
- **Rationale**: Small local models sometimes wrap JSON in prose or invent details. A prompt cannot guarantee "no invented
  codes", so the check happens in code after the model replies. Tests show the behavior (`test_llm_output_is_sanitized`,
  `test_invalid_llm_output_is_handled`).
- **Alternatives considered**: Trusting the model output (rejected: it breaks the "no invented definitions" principle).
  Schema-constrained decoding (possible later, since Ollama accepts a JSON schema as `format`; the current code sends
  generic JSON mode).

## 4. Verified reference data and retrieval

- **Decision**: The OBD-II dataset (69 codes) and the knowledge base (30 articles) are JSON files in `backend/app/data/`,
  loaded once and cached. Codes are looked up exactly. Articles are ranked with a small BM25-style scorer over keywords,
  titles, and body text (stemmed, stop-words removed), with a minimum score of 4.0 and a cut-off at 40% of the best score.
  Chat and diagnosis both use it.
- **Rationale**: The corpus is small and curated. A deterministic scorer gives the same results on every run and can be
  tested directly (`test_knowledge.py`). It adds no service or model.
- **Alternatives considered**: Embeddings with a vector index (needs an embedding model, and the results vary between
  runs, which would weaken "verified only"). SQLite FTS5 (a reasonable future option; not needed at this size).

## 5. Severity, warnings, and red flags

- **Decision**: Severity is the maximum of: each verified code's rated severity; matched articles rated high or critical
  (top two only); and red-flag regexes in `diagnostic_engine.py`. Critical red flags add a "do not continue driving"
  sentence. An unknown code raises severity to at least moderate. The AI never changes severity.
- **Rationale**: Safety severity must not depend on a model that can be wrong or can be talked around. The rules are
  readable, and each one has a test.
- **Alternatives considered**: Letting the model rate severity (rejected for the reason above). A larger rule set (more
  coverage; not yet needed).
- **Known limit**: Red-flag regexes cover the listed symptom families only. Other symptoms get severity from matched
  articles and codes, not from the regexes.

## 6. Chat transport and streaming

- **Decision**: `POST /api/chat/stream` returns `text/event-stream` from a `StreamingResponse`. Events are `meta` (once),
  `token` (per chunk), and `done` (once, with the stored message ID and status). `POST /api/chat` returns the whole reply as
  JSON for simple clients. The browser reads the stream with `fetch`. `X-Accel-Buffering: no` is set for reverse proxies.
- **Rationale**: Chat needs a request body, and `EventSource` only does GET, so `fetch` with a stream reader is used.
  `StreamingResponse` needs no extra framework.
- **Alternatives considered**: WebSockets (a bidirectional channel that the app does not need). Polling (more requests for
  the same result).
- **Note**: There is no separate `error` event. A model failure is sent as fallback text in `token` events, and the `done`
  event carries the status (`unavailable`, or `interrupted` after partial output).

## 7. Sign-in for a local app (temporary)

- **Decision**: Stateless tokens. The payload is `{"sub": identifier, "exp": timestamp}`, base64url encoded and signed with
  HMAC-SHA256 using `AUTH_SECRET`. The one-time code is checked against `OTP_DEV_CODE` with a constant-time comparison.
  Tokens last `AUTH_TOKEN_TTL_HOURS` (default 12). The frontend keeps the token in `localStorage`.
- **Rationale**: There is no user table and no mail or SMS provider, so a stateless token is the smallest mechanism that
  meets FR-026 to FR-028. Tampering and expiry are tested (`test_tampered_and_expired_tokens_rejected`).
- **Alternatives considered**: A JWT library (not needed for one issuer and one verifier). Server-side sessions (need a
  store). Real one-time codes by email or SMS (a separate feature; see section 13).
- **Risks accepted for now**: The default `AUTH_SECRET` is a development value and must be replaced. `localStorage` is
  readable by any script running on the page; the UI renders text without injecting HTML (`RichText`, with a test) to reduce
  that risk.

## 8. Rate limiting

- **Decision**: An in-memory sliding one-minute window per client address and bucket, implemented as HTTP middleware. Buckets:
  sign-in (`/api/auth/*` POST), 10 per minute; AI (`POST /api/diagnostics/analyze` and `/api/chat*`), 20 per minute; all
  other `/api` requests, 120 per minute. `/api/health` and CORS preflight requests are not counted.
- **Rationale**: One process and one user, so a shared store is unnecessary. The sign-in bucket slows guessing of the
  one-time code.
- **Alternatives considered**: Redis or a rate-limit library (needed for several processes; not needed now).
- **Known limit**: The key is the direct client address. Behind a reverse proxy, every request would share the proxy's
  address, so a trusted-proxy setting is needed before deployment. The counters reset on restart.

## 9. Error responses and logging

- **Decision**: Custom handlers return `{"error": code, "detail": ...}` for HTTP errors (`http_error`), validation errors
  (`validation_error`, with a list of `{field, message}`), and unexpected errors (`internal_error`, generic message, traceback
  logged on the server). Each request is logged with a short request ID, status, and duration.
- **Rationale**: The UI handles one error shape. No internal detail leaves the server.
- **Alternatives considered**: FastAPI's default `{"detail": ...}` shape (inconsistent with the other error codes).
- **Gap**: The request ID is set in the `X-Request-ID` header, but no test checks it. Token counts are not logged.

## 10. Frontend

- **Decision**: React 19 with TypeScript, Vite, Tailwind CSS 4, shadcn/ui-style primitives (Radix and cva), Lucide icons, and
  Recharts for the dashboard charts. A typed fetch client (`lib/api.ts`). The session is read through `useSyncExternalStore`
  so the app switches between sign-in and the main layout when the session changes, including across tabs.
- **Rationale**: The stack named in the README. A single-page app suits a dashboard with many views and no need for
  server rendering.
- **Alternatives considered**: Next.js (server rendering that a local SPA does not need).

## 11. PDF reports

- **Decision**: ReportLab builds the PDF in memory. User-entered text is escaped (`xml.sax.saxutils.escape`) before it is put
  into paragraphs. The file is named `autosense-report-{id}.pdf` and sent as an attachment.
- **Rationale**: Fully offline, with no browser and no system libraries. Escaping stops markup in user text from breaking or
  altering the report (`test_pdf_handles_markup_in_user_text`).
- **Alternatives considered**: WeasyPrint or wkhtmltopdf (more system dependencies). A headless browser (much heavier).

## 12. Testing approach

- **Decision**: Backend tests run with `LLM_MODE=mock` and a temporary database. These environment settings are set in
  `tests/conftest.py` before the app is imported. `set_llm_override` replaces the model with a fake (`FakeLlm`) to force
  failures and malformed output. Frontend tests use Vitest and React Testing Library.
- **Rationale**: The suites need no model and no network, so they run in seconds. Failure paths are tested by design,
  not by chance.
- **Alternatives considered**: Recorded Ollama responses (not needed; the fake model is simpler and more precise).

## 13. Deferred decisions (not in v1)

- **Real one-time codes**: generate, store with expiry, and deliver by email or SMS. Needs a provider and secrets.
- **Per-user data separation**: add an owner to vehicles, diagnoses, and conversations, and filter every query by owner.
- **PostgreSQL**: the switch changes only the database URL and driver. The JSON column and the UTC type should carry over,
  but this has not been tried.
- **Trusted-proxy rate limiting** and token-usage logging, as described in sections 8 and 9.

## Open items

1. **Chat context size.** The code keeps the last 10 stored messages, which is about 5 exchanges. The spec asks for 10
   exchanges. Choose one and change `chat_history_window` or the spec.
2. **Interrupted chat replies.** The partial text is saved as the reply. Only the live `done` event says `interrupted`; the
   stored message does not record it. The sibling chatbot spec (001) discards partial text instead. No test covers this path.
3. **README test counts.** The README says 41 backend and 20 frontend tests. The suites now have 50 and 25. The README needs
   updating; this spec does not change it.
