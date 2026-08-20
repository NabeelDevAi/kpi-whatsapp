# KPI Chat Data Entry System (POC)

Conversational KPI data collection over a messaging channel. Field reporters send
free-text messages (Urdu script / Roman Urdu / English) to a designated phone
number; a LangGraph + OpenAI agent extracts KPI values, asks for missing ones
across turns, persists everything to SQLite, and replies via a callback API.
A monitoring dashboard traces every turn, LLM call, and HTTP exchange.

Implements `KPI_Chat_System_SRS_FRD.docx` (KPI-POC-001 v1.0).

## Setup

```powershell
# 1. Install dependencies (venv already exists)
.\venv\Scripts\pip install -r requirements.txt

# 2. Configure environment
#    Copy .env.example to .env and set your OpenAI API key:
#      OPENAI_API_KEY=sk-...
#      OPENAI_MODEL=gpt-4.1-mini

# 3. Migrate and create a dashboard user
.\venv\Scripts\python manage.py migrate
.\venv\Scripts\python manage.py createsuperuser

# 4. Run
.\venv\Scripts\python manage.py runserver
```

## Demo script

1. Open http://127.0.0.1:8000/dashboard/ and log in.
2. Go to **Simulator**, pick a phone number:
   - `+923001111111` → KPI List 1 (Fajr / Tafseer / Dars / Weekly Risala — 8 KPIs)
   - `+923002222222` → KPI List 2 (Madaris & Educational Stats — 23 KPIs)
3. Try the four cases:
   - **Case 1 (full)**: one message with every value, e.g. *"fajr 5 halqay 120 afraad, tafseer 3, dars masajid 10 qareeb 4 ghar 6 chowk 2, risala 50"*
   - **Case 2 (partial)**: *"fajr ke 5 halqay hain"* → values saved, agent asks the next missing KPI
   - **Case 3 (no data)**: *"assalam o alaikum"* → nothing saved, agent asks the first pending KPI
   - **Case 4 (already complete)**: any message after completion → summary returned, nothing overwritten
4. Watch **Submissions** fill in live; open a submission → turn logs → **Full trace**
   for the LangGraph node timeline, both LLM calls, extracted JSON, and timings.
5. **HTTP Log** shows every inbound webhook POST and outbound callback (auto-refreshes).
6. Use **Reset submission** on a submission's detail page to run scenarios again.

## API

| Endpoint | Method | Description |
|---|---|---|
| `/api/webhook/incoming/` | POST | `{"phone_number": "...", "message": "..."}` → `{"status": "received"}`; 400 for invalid payload / unregistered number |
| `/api/simulator/callback/` | POST | Dev stand-in for the external system's callback API |

Outbound replies POST `{"phone_number", "message"}` to `EXTERNAL_CALLBACK_URL`
(1 retry after 2s, then logged and dropped — FR-002).

## Configuration

| Setting | Where | Notes |
|---|---|---|
| Phone → KPI list mapping | `agent/kpi_config.py` (`PHONE_KPI_MAPPING`) | Add a number = add one dict entry |
| KPI lists | `agent/kpi_config.py` (`KPI_LISTS`) | `HEADER` items are display-only (FR-008) |
| OpenAI key / model | `.env` | `gpt-4.1-mini` by default |
| Callback URL | `.env` `EXTERNAL_CALLBACK_URL` | Points at the simulator endpoint by default |
| Webhook IP whitelist | `.env` `ALLOWED_WEBHOOK_IPS` | Comma-separated; empty = allow all (dev) |

## Architecture

- `webhook/` — receiver endpoint (FR-001), IP whitelist middleware, outbound sender
  (FR-002), models: `KPISubmission`, `ConversationState`, `AgentTurnLog`, `HttpLog`
- `agent/` — LangGraph `StateGraph` with nodes N1–N11 per SRS §4.2; two LLM calls
  per turn (extraction with JSON mode + reply composition in the user's language);
  values validated as non-negative integers with Urdu/Arabic digit normalization
- `dashboard/` — login-protected monitoring UI (FR-011..FR-014) + chat simulator + reset

Key behavior decisions (agreed during planning):
- Fully synchronous processing (POC) — no queue
- `pending` is always re-derived from saved values, so crash-resume (AC-10) is automatic
- FR-010 skip logic: dodge twice → KPI deferred; after the first full pass the agent
  circles back once; still-missing KPIs keep the submission ACTIVE
- Case 4 is permanent for the agent; the dashboard Reset button exists for testing

## Tests

```powershell
.\venv\Scripts\python manage.py test
```

36 tests cover all four routing cases, multi-turn completion, skip/circle-back,
digit normalization, invalid-value re-asks, unknown-phone rejection, idempotency,
callback retry, crash-resume, dashboard auth, and the simulator feed.
LLM calls are mocked; live extraction quality (AC-06/AC-07) is validated manually
via the simulator with a real API key.
