# Data Model: AutoSense AI Vehicle Diagnostic Assistant

Persistence is SQLite through SQLAlchemy (`backend/app/models.py`). Tables are created at startup by `init_db()`. Reference
data is read-only JSON and is not in the database. Sign-in tokens are stateless and are not stored.

All date-times are stored in UTC. The database layer returns them as timezone-aware values.

## Persisted entities

### Vehicle (table `vehicles`)

| Field | Type | Rules |
|---|---|---|
| `id` | integer, primary key | Assigned by the database. |
| `manufacturer` | text, max 60 | Required. Trimmed. Must not be blank. |
| `model` | text, max 60 | Required. Trimmed. Must not be blank. |
| `year` | integer | 1980 to next calendar year (FR-001). |
| `fuel_type` | text, max 20 | One of `petrol`, `diesel`, `hybrid`, `electric`, `lpg`, `cng`. |
| `transmission` | text, max 20 | One of `manual`, `automatic`, `cvt`, `dct`. |
| `engine_capacity_cc` | integer, nullable | 50 to 10,000 when given. The form clears it for electric vehicles. |
| `odometer_km` | integer | 0 to 3,000,000. Raised by a higher odometer on a diagnosis or service record. |
| `nickname` | text, max 60, nullable | Optional. |
| `created_at` | date-time | Set on creation. |

Rules:
- Deleting a vehicle deletes its diagnoses and service records (FR-002). Conversations that named it keep their messages, and
  their `vehicle_id` is set to null.
- `PUT /api/vehicles/{id}` writes every field from the request, including `odometer_km`. A lower value in an edit **lowers**
  the odometer. Only diagnoses and service records raise it automatically. See Open items.

### DiagnosticSession (table `diagnostic_sessions`; "diagnosis" in the UI)

| Field | Type | Rules |
|---|---|---|
| `id` | integer, primary key | Assigned by the database. |
| `vehicle_id` | integer, foreign key to `vehicles`, indexed | Required. Cascade delete. |
| `symptoms` | text | May be empty when at least one code is given. Max 3,000 characters, trimmed. |
| `observations` | text, nullable | Max 3,000 characters. |
| `codes` | JSON list of strings | Uppercased, de-duplicated, valid OBD-II format, at most 20. |
| `topics` | JSON list of strings | Holds the ID of the top-ranked knowledge article only, or nothing. Used for recurring problems. |
| `severity` | text, max 10, indexed | `low`, `moderate`, `high`, or `critical`. Copied from `result.severity`. |
| `odometer_km` | integer | The reading used for this diagnosis: the request value, or the vehicle's current reading. |
| `result` | JSON | The full `DiagnosticResult` (below). Stored once, never edited. |
| `created_at` | date-time, indexed | Set when saved. |

Rules:
- A diagnosis is created by `POST /api/diagnostics/analyze` and is never edited. It can be deleted.
- Saving raises the vehicle's odometer if the request reading is higher (FR-016).

### DiagnosticResult (JSON inside `DiagnosticSession.result`; not a table)

| Field | Type | Rules |
|---|---|---|
| `severity` | enum | As above. Set by rules only (FR-010). |
| `severity_reasons` | list of text | Why the severity was set. Always at least one item. |
| `verified_findings` | list of `VerifiedCode` | One per submitted code. `status` is `verified` (fields from the dataset) or `not_in_dataset` (no definition, a note only). |
| `knowledge_matches` | list of `KnowledgeMatch` | Up to 3 articles, with `score`. |
| `possible_causes` | list of `PossibleCause` | Up to 12, de-duplicated. `source` is `obd_dataset` or `knowledge_base`. |
| `ai_hypotheses` | list of `AiHypothesis` | Up to 4. `confidence` is `low` or `medium` only. Always unverified (FR-012, FR-013). |
| `ai_summary` | text, nullable | Dropped if it cites a code the user did not enter. |
| `follow_up_questions` | list of text | Up to 3. |
| `inspection_steps` | list of text | Up to 10 from the dataset and articles. One more line is added for high or critical severity. |
| `safety_warnings` | list of text | From dataset safety notes, articles, and critical red flags. De-duplicated. |
| `uncertainty` | text | Always present (FR-014). Stronger wording for high or critical severity. |
| `disclaimer` | text | Always the same preliminary-analysis disclaimer. |
| `ai` | `AiStatus` | `mode` (`ollama` or `mock`), `model`, `status` (`ok`, `unavailable`, `invalid_output`, or `mock`), and a `message`. |

### ServiceRecord (table `service_records`)

| Field | Type | Rules |
|---|---|---|
| `id` | integer, primary key | Assigned by the database. |
| `vehicle_id` | integer, foreign key to `vehicles`, indexed | Required. Cascade delete. |
| `task` | text, max 40 | Required. Matched to the generic task list by name, ignoring case. A name that matches nothing is stored but affects no reminder. |
| `service_date` | date | Required. |
| `odometer_km` | integer | 0 to 3,000,000. Raises the vehicle's reading if higher. |
| `notes` | text, max 300, nullable | Optional. |

Rules:
- Only the newest record for each task (by service date) sets that task's status.
- A record can be deleted only through its own vehicle (`/api/vehicles/{vehicle_id}/services/{service_id}`); other vehicles get
  "not found".

### Conversation (table `conversations`; the AI Mechanic chat)

| Field | Type | Rules |
|---|---|---|
| `id` | integer, primary key | Assigned by the database. |
| `vehicle_id` | integer, foreign key to `vehicles`, nullable | Optional link to a vehicle. Set to null if the vehicle is deleted. |
| `title` | text, max 120 | The first 60 characters of the first message. |
| `created_at` | date-time | Set on creation. |

Rules:
- Created by the first chat message that has no `conversation_id`. A later message can set or change `vehicle_id`.
- There is no owner. Every signed-in identifier can see every conversation (Assumptions in the spec).
- The list endpoint returns the 50 newest. Deleting a conversation deletes its messages.

### Message (table `messages`)

| Field | Type | Rules |
|---|---|---|
| `id` | integer, primary key | Assigned by the database. Returned as `message_id` in the `done` event. |
| `conversation_id` | integer, foreign key to `conversations`, indexed | Required. Cascade delete. |
| `role` | text, max 10 | `user` or `assistant`. |
| `content` | text | User messages: 1 to 2,000 characters, trimmed, not blank. Assistant messages: the reply text. |
| `sources` | JSON list | Each item is `{kind, id, title}`, where `kind` is `obd_dataset` or `knowledge_base`. Empty for user messages. |
| `ai_mode` | text, max 10, nullable | On assistant messages: `ollama`, `mock`, or `fallback`. |
| `created_at` | date-time | Set on creation. |

Rules:
- The user message is saved before the model is called, so it remains even if the model fails.
- The assistant message is saved after the reply finishes, the fallback text is used, or the stream stops. A stream that
  stopped early keeps its partial text, with `ai_mode` `ollama`. **The stored message does not record that the reply was
  interrupted**. That status is sent only in the live `done` event. See Open items.
- The chat context is the last 10 stored messages of the conversation (FR-020).

## Reference data (read-only JSON, not in the database)

### OBD-II code (`backend/app/data/obd2_codes.json`, 69 entries)

Fields: `code` (pattern `^[PBCU][0-3][0-9A-F]{3}$`), `title`, `system`, `severity`, `symptoms`, `causes`, `inspection`,
and an optional `safety`. Severity counts: moderate 32, high 25, low 10, critical 2. Codes are generic SAE J2012 definitions
only. The file is checked by `test_dataset_integrity`.

### Knowledge article (`backend/app/data/knowledge_base.json`, 30 entries)

Fields: `id` (for example `kb-brake-grinding`), `title`, `summary`, `keywords`, `causes`, `inspection`, `severity`, and an
optional `safety`. The keywords and body text are the retrieval index (built once and cached).

### Sample vehicles (`backend/app/data/sample_vehicles.json`, 5 entries)

Loaded by `python -m scripts.init_db --seed` when the vehicle table is empty: a 2018 petrol Toyota Corolla, a 2015 petrol Honda
Civic, a 2016 diesel Volkswagen Golf TDI, a 2013 petrol Ford Focus, and a 2021 electric Tesla Model 3.

## Derived values (computed on request, not stored)

- **Maintenance status** (per vehicle and generic task): the ratio is the larger of months-since-service over the month interval
  and km-since-service over the km interval. Status is `overdue` at 1.0 or more, `due_soon` at 0.85 or more, `ok` otherwise, and
  `no_record` when no matching service exists. Electric vehicles skip combustion-only tasks.
- **Health score** (0 to 100): starts at 100. Subtracts the sum of severity penalties for diagnoses in the last 90 days (critical
  25, high 15, moderate 7, low 2, capped at 60), then 5 per recurring problem (capped at 15), then 5 per overdue task (capped at
  15). Labels: 80 or more `good`, 60 or more `fair`, 40 or more `attention`, below 40 `poor`.
- **Recurring problem**: a code, or an article ID in `topics`, that appears in two or more diagnoses of the same vehicle.
  Sorted by number of occurrences.
- **Dashboard trend**: for each of the last 30 UTC dates, the number of diagnoses and the number that were high or critical.
- **Reminders**: maintenance items that are `overdue` or `due_soon` across all vehicles, overdue first, up to 8.

## Sign-in token (not stored)

Payload: `sub` (the normalised email, or phone number with digits and an optional leading `+`) and `exp` (Unix time, 12 hours
after issue by default). Signed with HMAC-SHA256 and `AUTH_SECRET`. There is no server-side session and no logout endpoint.
The client clears its copy, and the token stays valid until it expires.

## State and lifecycle

- Vehicles: created, updated (`PUT` replaces all fields), deleted. No other states.
- Diagnoses: created once and then only read or deleted.
- Service records: created and deleted.
- Conversations and messages: created by chat; messages are never edited; conversations are deleted as a whole.
- No automatic deletion (retention) exists. Data stays until a user deletes it.

## Open items

1. **Edits can lower the odometer.** `PUT /api/vehicles/{id}` takes the submitted `odometer_km` as is, but diagnoses and service
   records only raise it. Decide whether the edit should refuse a lower value.
2. **Interrupted replies are not marked in storage.** The `interrupted` status is sent only in the live `done` event. Decide
   whether to store the status (a new column) or keep it as a live-only signal.
