# Real-Estate Agent — How It Works

A bilingual (English / Arabic) WhatsApp-style AI agent that **qualifies property buyers**,
**matches them to listings**, **scores the lead**, and **books a viewing** — all through a
short, natural conversation. It is built as its own isolated module and shares only
infrastructure (config, DB, Redis) with the aesthetic agent.

---

## 1. Does it use the OpenAI key?

**Yes.** The agent uses OpenAI's **`gpt-4o-mini`** model (via `langchain-openai`) for all
natural-language understanding. The key is read from `OPENAI_API_KEY` in `.env`.

It never uses the LLM to *write* the customer-facing replies — those are fixed, curated
bilingual templates (so responses stay on-brand, safe, and free). The LLM is used only to
**understand** the customer's messages. There are up to **5 small LLM calls**, each returning
a tiny structured object (not free text):

| LLM call | When it runs | What it decides |
|---|---|---|
| **Language detector** | First turn only | `en` or `ar` |
| **Slot extractor** | Every turn | Pulls budget / bedrooms / area / etc. out of the message |
| **Guardrail classifier** | Only when a reply doesn't answer the question | `hostile` / `off_topic` / `unclear` |
| **Booking-intent classifier** | After listings are shown | Is the customer saying "yes, book it"? |
| **Timeline urgency** | When qualification completes | `near` / `mid` / `far` → drives the lead tier |

> **Cost note:** a typical full conversation is ~7 turns → roughly 8–10 `gpt-4o-mini` calls,
> each a few hundred tokens. Replies themselves cost nothing (templates). Matching, scoring
> rules, and persistence are plain code / DB — no LLM.

---

## 2. Tech stack

| Concern | Technology |
|---|---|
| Orchestration | **LangGraph** `StateGraph` (nodes route with `Command(goto=...)`) |
| LLM understanding | **OpenAI `gpt-4o-mini`** via `langchain-openai`, structured output |
| Conversation memory | **Redis checkpointer** (falls back to in-process `MemorySaver` if no `REDIS_URL`) |
| Database | **Supabase** (`properties`, `qualified_leads`, `appointment`) |
| API | **FastAPI** — `POST /api/agents/realestate-agent` |

---

## 3. The conversation flow

The agent is **turn-based**: one customer message = one run of the graph. Memory (the slots
collected so far) is keyed by `thread_id` (the customer's phone number), so it only ever asks
for the **next missing detail**.

```mermaid
flowchart TD
    IN([Customer message]) --> LD[language_detector<br/>EN / AR · first turn only]
    LD --> LQ{lead_qualifier<br/>extract slots + route}

    LQ -->|missing slot| G{reply answered<br/>the question?}
    G -->|no · hostile/off-topic/unclear| GENTLE[ask_* node<br/>gentle re-ask]
    G -->|yes / first ask| ASK[ask_* node<br/>ask next question]
    GENTLE --> OUT([reply · wait for next msg])
    ASK --> OUT

    LQ -->|all slots filled| PM[property_matcher<br/>query listings · tenant-scoped]
    PM --> LS[lead_scorer<br/>HOT / WARM / COLD]
    LS --> SL[save_lead<br/>qualified_leads]
    SL --> GR[generate_response<br/>show up to 3 listings]
    GR --> OUT

    LQ -->|customer confirms 'book it'| BV[book_viewing<br/>appointment row]
    BV --> GR2[generate_response<br/>confirmation]
    GR2 --> OUT
```

### The 6 details it collects (BANT-style)

| Slot | Meaning | Example answers |
|---|---|---|
| `budget` | Price range | "2M AED", "up to 800k" |
| `investor_type` | Authority | "investment" → investor, "to live in" → end-user |
| `bedrooms` | Need | "2", "studio", "3+" |
| `area` | Location | "Dubai Marina", "Downtown" |
| `move_timeline` | Timeline | "ASAP", "3 months", "this year" |
| `financing` | Payment | "cash", "mortgage" |

---

## 4. What each node does

- **`language_detector`** — detects EN/AR once and pins it so every reply is localized.
- **`lead_qualifier`** (the hub) — on every turn: extracts any slots the message contains,
  merges them into memory, then decides where to go:
  - still-missing slots → route to that slot's question node;
  - reply didn't answer → run the **guardrail** and re-ask gently;
  - all slots filled → go match; or if listings were already shown and the customer
    confirms → go book.
- **`ask_budget` / `ask_investor_type` / `ask_bedrooms` / `ask_area` / `ask_move_timeline` /
  `ask_financing`** — each asks one localized question and ends the turn. If the previous
  reply was hostile/off-topic/unclear, it prepends a gentle line.
- **`property_matcher`** — queries the tenant's `properties`, filtered by `company_name`,
  bedrooms (normalized to a number), area (fuzzy match), and price ≤ parsed budget ceiling.
- **`lead_scorer`** — HOT = has matches + near-term timeline; COLD = no matches or far-off;
  WARM = everything in between.
- **`save_lead`** — writes the full buyer profile + tier to `qualified_leads`.
- **`book_viewing`** — on confirmation, writes a viewing to `appointment`.
- **`generate_response`** — composes the final bilingual reply (listings, confirmation, or
  "no match — widen search?").

---

## 5. Guardrails (irrelevant / angry / unclear replies)

When the agent has asked a question and the customer's reply **adds no answer**, it classifies
the message and re-asks **gently**, never repeating robotically:

| Category | Example customer message | Agent's gentle prefix (EN) |
|---|---|---|
| `hostile` | "this is stupid, stop wasting my time" | "I hear you, and I'm here to help — no pressure at all." |
| `off_topic` | "who won the football match?" | "No problem at all." |
| `unclear` | "asdfghjk" | "Sorry, I didn't quite catch that." |

…then it re-asks the same question. Arabic gets Arabic prefixes. As soon as a valid answer
comes in, the flow continues normally.

---

## 6. Memory & multi-tenancy

- **Memory:** the graph is compiled with a checkpointer keyed by `thread_id`. Redis is used
  when `REDIS_URL` is set; otherwise an in-process store keeps the conversation alive for the
  server's lifetime (fine for local testing).
- **Multi-tenancy:** every DB read/write is scoped by `company_name`, so one business never
  sees another's properties, leads, or appointments. You pass `company_name` in each request.

---

## 7. API

### Talk to the agent
`POST /api/agents/realestate-agent`
```json
{
  "message": "Hi, I want to buy an apartment",
  "thread_id": "buyer-1",
  "company_name": "DemoRealty",
  "customer_name": "Ahmed"
}
```
Keep `thread_id` the same across turns to continue the conversation; change only `message`.
The response contains `response` (reply text) plus the accumulated state (`budget`, `area`,
`lead_tier`, `matched_properties`, …).

### View captured leads
`GET /api/admin/qualified-leads?company_name=DemoRealty` → all qualified leads, newest first.

---

## 8. Example conversation (annotated)

> Customer messages are what the buyer types; **BOT** is the agent's reply; *italics* explain
> what happens internally.

```
Customer: Hi, I want to buy an apartment
BOT:      To find the best options for you, what budget are you working with?
          (language detected = en; no slots yet → ask budget)

Customer: around 2 million AED
BOT:      Are you buying as an investment, or to live in yourself?
          (slot extractor → budget = "2 million AED"; next missing = investor_type)

Customer: it's an investment
BOT:      How many bedrooms are you looking for?
          (investor_type = investor)

Customer: this is taking forever, ugh
BOT:      I hear you, and I'm here to help — no pressure at all.
          How many bedrooms are you looking for?
          (no slot found + hostile → gentle re-ask of the SAME question)

Customer: 2 bedrooms
BOT:      Which area or community would you prefer?
          (bedrooms = "2 bedrooms" → normalized to "2" for matching)

Customer: Dubai Marina
BOT:      When are you looking to move or complete the purchase?

Customer: within 3 months
BOT:      Will you be paying in cash, or financing with a mortgage?

Customer: cash
BOT:      Based on your requirements, here are some options:
          • Apartment - 2 BR - Dubai Marina - 1,650,000 AED
          • Apartment - 2 BR - Dubai Marina - 1,800,000 AED
          • Apartment - 2 BR - Dubai Marina - 1,950,000 AED
          Would you like to book a viewing?
          (all slots filled → match 3 listings → urgency "near" + has matches
           → tier = HOT → saved to qualified_leads)

Customer: yes book a viewing
BOT:      Your viewing request is registered. One of our agents will confirm the time shortly.
          (booking-intent = yes → row written to appointment)
```

**Arabic works identically** — if the first message is Arabic, every question, gentle prefix,
and listing line comes back in Arabic.

---

## 9. Configuration (`.env`)

| Variable | Purpose |
|---|---|
| `OPENAI_API_KEY` | Required — powers all understanding (`gpt-4o-mini`) |
| `SUPABASE_URL` / `SUPABASE_KEY` | DB access. Use the **secret / service_role** key server-side (bypasses RLS) |
| `REDIS_URL` | Optional — enables shared, persistent conversation memory |
| `SUPABASE_TABLE_PROPERTIES` | Defaults to `properties` |
| `SUPABASE_TABLE_QUALIFIED_LEADS` | Defaults to `qualified_leads` |
| `SUPABASE_TABLE_APPOINTMENT` | Defaults to `appointment` |

---

## 10. File map

```
app/agents/realestate/
├── state/agentstate.py        # State + slot definitions + extraction schema
├── graph/realestate_graph.py  # The LangGraph wiring
├── invoke/realestate_invoke.py# Entrypoint + checkpointer (Redis / memory)
└── Nodes/
    ├── languagedetector.py    # EN/AR
    ├── leadQualifier.py        # extract slots, guardrail, route (the hub)
    ├── questions.py            # bilingual questions + gentle re-ask prefixes
    ├── Budget_node.py, Bedrooms_Node.py, Area_Node.py,
    │   Investor_enduser_Node.py, Move_timeline_Node.py, Cash_mortgage.py
    ├── propertymatcher.py      # match listings (tenant-scoped)
    ├── leadscorer.py           # HOT / WARM / COLD
    ├── save_lead.py            # persist qualified lead
    ├── appointments_Node.py    # book viewing
    └── generate_response.py    # compose final bilingual reply
```

---

## 11. Testing quickly

- **Swagger:** http://127.0.0.1:8010/docs → `POST /api/agents/realestate-agent`.
- **Interactive CLI:** `python scripts/chat_realestate.py --company DemoRealty`.
- **View data through code:** `python scripts/dump_tables.py`.
