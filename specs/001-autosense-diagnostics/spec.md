# Feature Specification: AutoSense AI Vehicle Diagnostic Assistant

**Feature Branch**: `001-autosense-diagnostics` (no branch; the spec directory is the identifier. The feature is already built on `main`, so this spec is written from the code)

**Created**: 2026-12-19

**Status**: Implemented. Written from the code at commit `b981daf` and checked against the test suites (50 backend and 25 frontend tests passing on 2026-12-19).

**Input**: User description: "Local-first automotive diagnostic assistant. Register vehicles, describe symptoms, enter OBD-II codes, and get verified reference data plus clearly labelled AI hypotheses, a severity assessment, safety warnings, inspection steps, and a downloadable PDF report. All AI runs locally through Ollama." (README.md)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Diagnose a vehicle problem (Priority: P1)

A driver picks a registered vehicle, describes symptoms and/or enters OBD-II codes, and receives a preliminary analysis. The result has a severity rating with reasons, safety warnings, inspection steps, and verified reference information kept apart from AI hypotheses. A disclaimer says the result is not a confirmed diagnosis.

**Why this priority**: This is the core value of the product. Without it, nothing else matters.

**Independent Test**: Analyze a registered vehicle with codes `P0301` and `P0171` and the symptom "shakes at idle". Confirm that a result is saved with a severity, verified findings, and AI hypotheses labelled unverified.

**Acceptance Scenarios**:

1. **Given** a registered vehicle, **When** the driver submits symptoms or at least one OBD-II code, **Then** the diagnosis is saved and shown with severity, verified findings, possible causes, inspection steps, safety warnings, uncertainty text, and the disclaimer.
2. **Given** a code that is not in the local OBD-II dataset, **When** the diagnosis is shown, **Then** the code is listed as "not in dataset" with no definition, and no meaning is attributed to it.
3. **Given** a request with neither symptoms nor codes, **When** it is submitted, **Then** it is rejected with a message that asks for one of them.
4. **Given** the local AI is offline, **When** a diagnosis runs, **Then** the verified reference information is still returned and the AI status says it is unavailable.

---

### User Story 2 - Escalate red-flag symptoms (Priority: P1)

A driver describes a dangerous condition: loss of braking, steering lock, fire or burning smell, overheating, an oil pressure warning, a fuel leak or fuel smell, a flashing check-engine light, stalling while driving, or an airbag warning. The severity rises to match, and the warning tells the driver what to do.

**Why this priority**: A wrong severity in a safety situation is the highest-risk failure of this product.

**Independent Test**: Submit "the brake pedal goes to the floor". Confirm severity is `critical` and a safety warning says not to keep driving until the vehicle is checked.

**Acceptance Scenarios**:

1. **Given** a symptom that describes loss of braking, **When** the diagnosis is produced, **Then** the severity is `critical` and the warnings include a "do not continue driving" instruction.
2. **Given** any diagnosis, **When** the AI produces its output, **Then** the AI cannot raise or lower the severity or remove a warning.
3. **Given** a flashing check-engine light, **When** the diagnosis is produced, **Then** the severity is at least `high`.

---

### User Story 3 - Look up OBD-II codes (Priority: P2)

A driver searches the local OBD-II dataset by text, system, and severity, and opens a code to see its symptoms, common causes, inspection steps, and safety notes. No network access is needed.

**Why this priority**: It gives verified reference information without any AI, so it works even when the model is offline.

**Independent Test**: Search for "coolant", then open `P0217`.

**Acceptance Scenarios**:

1. **Given** a search term, **When** results are shown, **Then** matching codes appear in relevance order with the total count.
2. **Given** a well-formed code that is not in the dataset (for example `P3999`), **When** it is opened, **Then** the reply says it is not in the local dataset and gives no definition.
3. **Given** a malformed code (for example `P03`), **When** it is requested, **Then** the request is rejected as an invalid format.

---

### User Story 4 - Manage vehicles and service history (Priority: P2)

A driver registers, edits, and deletes vehicles, logs services, and sees a maintenance status and an indicative health score for each vehicle.

**Why this priority**: Diagnoses are only useful when attached to a specific vehicle, and service history feeds the reminders and the health score.

**Independent Test**: Add a vehicle, log an oil change, and open the vehicle's health view.

**Acceptance Scenarios**:

1. **Given** a vehicle with an invalid year or a blank model, **When** it is saved, **Then** the save is refused and the invalid fields are named.
2. **Given** a logged service with an odometer reading above the vehicle's, **When** it is saved, **Then** the vehicle's odometer is updated to that reading.
3. **Given** a vehicle is deleted, **When** the deletion completes, **Then** its diagnoses and service records are deleted too.
4. **Given** an electric vehicle, **When** maintenance is shown, **Then** combustion-only tasks (engine oil, air filter, coolant) are not listed.

---

### User Story 5 - Ask the AI Mechanic follow-up questions (Priority: P2)

A driver asks the AI Mechanic about a code or a problem, sees the reply stream in, asks a follow-up in the same conversation, and sees which verified sources the reply used.

**Why this priority**: It is the conversational entry point, and follow-ups depend on context from earlier turns.

**Independent Test**: Ask "What does P0420 mean?", then "Is it safe to keep driving?". Confirm the second reply uses the first exchange and that verified sources are listed.

**Acceptance Scenarios**:

1. **Given** a message, **When** the streamed endpoint is used, **Then** the reply arrives as a `meta` event, then `token` events, then one `done` event.
2. **Given** a conversation with earlier turns, **When** a follow-up is sent, **Then** the model receives the most recent stored messages as context.
3. **Given** a question about a code that is not in the dataset, **When** the reply is produced, **Then** it says no verified definition is available.
4. **Given** the local AI is offline, **When** a message is sent, **Then** the reply is the verified reference text, labelled as a fallback, and the request does not fail.

---

### User Story 6 - Review history and download reports (Priority: P2)

A driver lists past diagnoses, filters them by vehicle and severity, opens one, downloads it as a PDF report, or deletes it.

**Why this priority**: Repeated problems are only visible if past diagnoses are kept and easy to review.

**Independent Test**: Run two diagnoses on the same vehicle, filter the history by severity, and download one PDF.

**Acceptance Scenarios**:

1. **Given** saved diagnoses, **When** the history is filtered by vehicle or severity, **Then** only matching items are listed, newest first.
2. **Given** a saved diagnosis, **When** its report is downloaded, **Then** a PDF attachment is returned that contains the verified and AI-labelled sections.
3. **Given** user text containing markup characters, **When** the report is generated, **Then** the characters are printed literally and the PDF is still produced.

---

### User Story 7 - Sign in with a one-time code (Priority: P2)

A user enters an email address or phone number, then a one-time code, and gets a signed session that lasts 12 hours. **This sign-in is temporary:** the code is a fixed development value, and no email or SMS is sent (see Assumptions).

**Why this priority**: Every feature sits behind sign-in, but the real delivery mechanism is not built yet.

**Independent Test**: Sign in with an email address and the code `1234`, then call a protected route with and without the token.

**Acceptance Scenarios**:

1. **Given** a valid email or phone number, **When** the user requests a code and enters the configured code, **Then** they are signed in and the session expires after 12 hours.
2. **Given** a wrong code, **When** it is submitted, **Then** sign-in fails with "Incorrect code" and no session is created.
3. **Given** a protected route, **When** it is called without a valid token, **Then** the request is rejected as not signed in.
4. **Given** an expired or altered token, **When** it is used, **Then** it is rejected.
5. **Given** more than 10 sign-in requests within a minute from one client address, **When** the next one is sent, **Then** it is rejected with a retry time.

---

### User Story 8 - See the dashboard and reminders (Priority: P3)

A driver sees totals, a severity distribution, a 30-day trend, recent diagnoses, maintenance reminders (overdue first), recurring problems, and whether the local AI is online.

**Why this priority**: It summarises the other features and does not block any of them.

**Independent Test**: With two diagnoses for the same code on one vehicle, confirm the dashboard reports one recurring problem.

**Acceptance Scenarios**:

1. **Given** saved data, **When** the dashboard opens, **Then** it shows the counts, severity distribution, 30-day trend, and up to 8 reminders.
2. **Given** the same code or article in two or more diagnoses of one vehicle, **When** the health view is shown, **Then** it is listed as a recurring problem.

---

### Edge Cases

- A chat message longer than 2,000 characters, or a symptom or observation longer than 3,000 characters, is rejected with a validation error.
- A blank chat message is rejected. A diagnosis with more than 20 codes is rejected.
- Codes are accepted in any case with surrounding spaces (`p0301 ` becomes `P0301`), and duplicates are removed.
- The model returns text that is not JSON: the diagnosis is kept, its AI status is `invalid_output`, and only verified information is shown.
- The model invents a code meaning or refers to an OBD-II code the user did not enter: that hypothesis or summary is dropped.
- The model reports `high` confidence: the displayed confidence is `medium`. AI confidence is never shown as high.
- The model stops partway through a chat reply: the live stream ends with status `interrupted`, and the partial text is stored as the reply. The stored message does not record the interruption (see Assumptions for the open decision).
- An electric vehicle with a symptom that mentions spark plugs, oil, or exhaust: the uncertainty text says combustion-engine items may not apply.
- A diagnosis submitted with an odometer reading lower than the vehicle's: the vehicle's recorded odometer is not reduced.
- A chat request that names a vehicle or conversation that does not exist: the request gets "not found".
- Mock mode is active: every AI output says it is mock output, not a real analysis.
- A client exceeds the request limit: it receives "too many requests" with a `Retry-After` header. The health check is not rate limited.
- An unexpected server error occurs: the response is a generic error message with no internal details.

## Requirements *(mandatory)*

### Functional Requirements

**Vehicles and service history**

- **FR-001**: Users MUST be able to add, view, edit, and delete vehicles. A vehicle has a manufacturer, model, year (1980 to next calendar year), fuel type (petrol, diesel, hybrid, electric, LPG, CNG), transmission (manual, automatic, CVT, DCT), odometer reading (0 to 3,000,000 km), and optionally an engine capacity (50 to 10,000 cc) and a nickname.
- **FR-002**: Deleting a vehicle MUST also delete its diagnoses and service records.
- **FR-003**: Users MUST be able to log a service (task, date, odometer, notes). A logged odometer above the vehicle's current reading MUST update the vehicle's reading.
- **FR-004**: The system MUST show a maintenance status for each generic task (overdue, due soon, ok, or no record). Intervals MUST be labelled as generic guidance that defers to the owner's manual. Electric vehicles MUST NOT be shown combustion-only tasks.
- **FR-005**: The system MUST show an indicative health score from 0 to 100 with a label (good, fair, attention, or poor) and MUST state the basis of the score.

**Verified reference data**

- **FR-006**: OBD-II definitions MUST come only from the local curated dataset. A code missing from the dataset MUST be reported as not in the dataset, with no definition.
- **FR-007**: Users MUST be able to search OBD-II codes by text, system, and severity, page through results, and open a code by its exact code.
- **FR-008**: Troubleshooting articles MUST be matched to a diagnosis or chat message using keyword matching on the symptom text and any codes entered. This matching MUST NOT call a model or any external service.

**Diagnosis**

- **FR-009**: A diagnosis MUST include at least one symptom description or one OBD-II code. Codes MUST match the OBD-II format after being uppercased, duplicates MUST be removed, and at most 20 codes are accepted. Symptoms and observations are limited to 3,000 characters each.
- **FR-010**: Severity (low, moderate, high, or critical) MUST be the highest of: the severity of each verified code, the severity of matched articles that are high or critical, and any red-flag match. Severity MUST NOT be set or lowered by the AI. An unrecognised code with no other signal MUST set severity to at least moderate.
- **FR-011**: Red-flag patterns MUST raise severity and add a safety warning. Critical patterns MUST also say the driver should not continue driving until a professional has checked the vehicle.
- **FR-012**: The result MUST keep verified findings, knowledge matches, and possible causes separate from AI hypotheses. AI hypotheses MUST be labelled unverified.
- **FR-013**: AI output MUST be limited to at most 4 hypotheses and 3 follow-up questions. AI confidence MUST be low or medium. Any summary or hypothesis that mentions an OBD-II code the user did not enter MUST be dropped. Output that cannot be read MUST produce status `invalid_output` and verified information only.
- **FR-014**: Every diagnosis MUST carry uncertainty text and the disclaimer. For high or critical severity, the uncertainty text MUST strongly recommend professional inspection.
- **FR-015**: If the local model is unreachable, times out, or returns an error, the diagnosis MUST still succeed with verified information and status `unavailable`.
- **FR-016**: Each diagnosis MUST be saved with its vehicle, symptoms, codes, severity, odometer reading, and full result. Users MUST be able to list them (filtered by vehicle and severity, newest first, up to 500), open one, delete one, and download a PDF report.
- **FR-017**: PDF reports MUST be generated locally, MUST show verified and AI-labelled sections separately, and MUST print user-entered text literally.

**AI Mechanic chat**

- **FR-018**: Users MUST be able to send a chat message of 1 to 2,000 characters (not blank) and receive a reply. The reply MUST stream as it is generated, or MUST be available as one complete response.
- **FR-019**: Each chat turn MUST look up verified references for codes in the message or the previous user message, and for matching articles. The references used MUST be returned with the reply as sources.
- **FR-020**: The model MUST receive the most recent stored messages of the conversation as context (see Assumptions for the window size).
- **FR-021**: For a code that is not in the dataset, the chat reply MUST say that no verified definition is available.
- **FR-022**: If the model is unavailable, the chat MUST return the verified reference text as a labelled fallback and MUST NOT fail the request.
- **FR-023**: Users MUST be able to list recent conversations (the latest 50), open one with its messages, and delete one.

**Dashboard**

- **FR-024**: The dashboard MUST show vehicle and diagnosis totals, the severity distribution, a 30-day trend, the 6 most recent diagnoses, up to 8 reminders (overdue first), and the number of recurring problems.
- **FR-025**: A code or article that appears in two or more diagnoses of the same vehicle MUST be reported as a recurring problem.

**Sign-in and platform**

- **FR-026**: Users MUST sign in before using any feature. The sign-in and health endpoints are the only ones available without a session.
- **FR-027**: Sign-in MUST accept an email address or phone number and a one-time code. While the temporary mode is active, the code MUST be the configured development code, and the response MUST state that no email or SMS was sent.
- **FR-028**: Session tokens MUST be signed, MUST expire after 12 hours, and MUST be rejected when altered or expired.
- **FR-029**: Requests MUST be limited per client address: 10 sign-in requests per minute, 20 per minute for diagnosis and chat, and 120 per minute for everything else. A limited request MUST receive "too many requests" and a `Retry-After` header.
- **FR-030**: All AI inference MUST go only to the configured local Ollama address. No cloud or paid AI service may be called, and no AI key is required.
- **FR-031**: When mock mode is active, every AI output MUST be labelled as mock output. Mock mode is for automated tests only.
- **FR-032**: Errors MUST use one shape: an `error` code and a `detail`. Validation errors MUST name the invalid fields. Unexpected errors MUST return a generic message with no internal details.
- **FR-033**: Each request MUST be logged with its method, path, status, duration, and a request ID that is also returned in the `X-Request-ID` header.
- **FR-034**: Browser requests MUST be accepted only from the origins listed in the configuration.

### Key Entities

- **Vehicle**: A registered car or van. Has identity, fuel type, transmission, odometer reading, and optional engine capacity and nickname.
- **Diagnostic Session** (called a diagnosis in the UI): One saved analysis of a vehicle, with symptoms, observations, codes, severity, odometer reading, and the full result.
- **Service Record**: One logged service for a vehicle (task, date, odometer, notes).
- **Conversation**: One AI Mechanic chat, optionally linked to a vehicle.
- **Message**: One user or assistant message in a conversation, with the sources and AI mode used for assistant replies.
- **OBD-II Code**: One entry in the local dataset (code, title, system, severity, symptoms, causes, inspection steps, and safety notes). Maintained by the project.
- **Knowledge Article**: One entry in the local troubleshooting knowledge base. Maintained by the project.
- **Session Token**: A signed sign-in token. It is not stored on the server.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All automated tests pass: 50 backend tests and 25 frontend tests as of 2026-12-19.
- **SC-002**: No code that is missing from the dataset receives a definition in any diagnosis, chat reply, or API response.
- **SC-003**: With Ollama stopped, every diagnosis and chat request in the test set returns a response with verified information. None returns a server error.
- **SC-004**: Every red-flag scenario in the test set produces the expected severity.
- **SC-005**: No API route other than the sign-in routes and the health check can be reached without a valid token.
- **SC-006**: A diagnosis on the default model completes within 60 seconds for 90% of runs on a CPU-only laptop. This is a proposed target. The README reports 20 to 60 seconds, and the timeout is 240 seconds.
- **SC-007**: A new user can follow the five-minute demo script in the README from a fresh clone, with Ollama installed, and complete every step without an error.

## Assumptions

- Single user, local deployment. The app runs on one machine with one SQLite file. Ollama runs on that machine or at a configured address.
- **Data is not separated per user.** Every signed-in identifier sees the same vehicles, diagnoses, and conversations (README "Login"). Per-user data separation is required before any shared or multi-user deployment.
- **Sign-in is temporary.** The one-time code is a fixed development value (`OTP_DEV_CODE`, default `1234`), and nothing is sent. Before real use, a generated code must be delivered by email or SMS and a private `AUTH_SECRET` must be set.
- The OBD-II dataset is a curated subset of generic SAE J2012 codes (69 codes). It is not exhaustive. "Verified" means "from the local curated dataset", not independently certified or checked against a manufacturer's service information.
- The troubleshooting knowledge base has 30 curated articles, written by the project.
- Maintenance intervals are generic rules of thumb, not manufacturer schedules. The health score is indicative only.
- English is the only language supported in the interface and prompts.
- **Open decision: chat context window.** The current setting is the last 10 stored messages (about 5 exchanges), set by `chat_history_window`. The sibling chatbot spec (001) uses 10 exchanges. Confirm which one is wanted.
- **Open decision: odometer edits.** Editing a vehicle can set a lower odometer reading. Diagnoses and service records only raise it. Confirm whether an edit should refuse a lower value.
- **Open decision: interrupted replies.** When the model stops partway through a chat reply, the partial text is stored as the reply. Only the live `done` event says `interrupted`; the stored message does not. The alternatives are to store the status or to discard the partial text, as the sibling chatbot spec (001) does. No automated test covers this path yet.
- Rate limits are per process and kept in memory. Behind a reverse proxy, the client address would be the proxy's, so a proxy-aware setting is needed before deployment.
- No automatic deletion. Diagnoses, conversations, and vehicles stay until a user deletes them.
- Out of scope for v1: live data from an OBD-II adapter, cloud or paid AI services, real one-time-code delivery, per-user data separation, manufacturer-specific codes, torque values, part numbers, prices, mobile apps, languages other than English, and billing.
