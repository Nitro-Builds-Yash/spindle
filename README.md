# Spindle

Spindle is the screen a caller keeps open next to the phone while cold-calling
small and mid-size manufacturers in India. It walks the call through eight
stages, lets the caller log each one with a single tap, and checks the record
before it's saved.

- Live app: https://spindle-call.vercel.app
- API health: https://call-copilot-api.onrender.com/health
- Walkthrough video notes: [docs/walkthrough-video.md](docs/walkthrough-video.md)

![Start screen](docs/screenshots/start.png)

## Why it exists

I built Spindle for DeepThought's Forward Deployed Engineer hiring challenge,
starting from 100 rewritten cold-call transcripts (T001 to T100) from
manufacturing clusters like Coimbatore, Pune, Rajkot, Peenya and Ankleshwar.
Reading them, a few things stood out:

- Calls are short. The median is 93.5 seconds and 68% end inside two minutes,
  so there's no time to read a script or fill in a form.
- 13% of calls ended with nothing logged at all.
- 31% reached the India arm of a multinational where "HQ decides".
- 13% reached the wrong person, or someone who had already left.
- 41% ended with "send it on WhatsApp" or a similar brush-off.

The bigger problem was the logging itself. The outcome a caller records often
doesn't match what happened on the call. A few examples from the transcripts:

- T010 and T099 were logged as "agreed to receive report", but one prospect
  was looking for a job and the other gave a colleague's number.
- T066 and T013 were logged as "not interested" or "do not call", but the
  person had left the company years earlier.
- T084 was logged as "do not call" even though the MD agreed to a report and a
  Thursday call.

So Spindle does two things: it keeps the caller on track during the call, and
it compares the chosen outcome with what was actually tapped before saving.

## What it does

**During a call**

- One screen per stage, with the lines the prospect is likely to say and four
  taps for what happened (keys 1 to 4 work too).
- A box for the prospect's own words, with voice dictation.
- As you type their words, Spindle notices when the call has moved on, for
  example "Sounds like Objection (stage 6)", and offers to jump there.
- "Suggest what to say" shows a line straight away and swaps in Gemini's
  suggestion when it arrives. It works offline too.
- If the connection drops, taps are kept in the browser and sent once you're
  back online.
- A practice phone, where an AI plays Ramesh Varma of Sri Balaji Precision, for
  rehearsing.

![Live call](docs/screenshots/live.png)

**When the call ends**

- Pick an outcome. Spindle checks it against the taps and warns you about
  things like "positive outcome, but stage 1 says wrong person".
- Set a callback time if one was agreed. It shows up under "People to call
  back", and you can add it to your calendar.

**Afterwards**

- Past calls lists every call with how far it got, where calls tend to end, and
  a CSV export.
- Calls left open for 30 minutes with no activity are closed automatically and
  kept out of the numbers.
- You can import a CSV call list and work through it one name at a time.

![Past calls](docs/screenshots/history.png)

## The eight stages

| # | Stage | What you're trying to do | What they often say |
|---|---|---|---|
| 1 | Opening | Reach the right person and say who you are | "From where? Spindle? Can you say it again?" |
| 2 | Purpose | Say why you called in words they can repeat | "What does an operational throughput report mean?" |
| 3 | Permission | Find out if now is a good time | "Call after 30 minutes, I'm on the plant floor." |
| 4 | Their business | Learn about their plant before talking about yours | "We do job work for Tier-1 auto OEMs." |
| 5 | Their need | Write down what they want to fix, in their words | "Our CNC scrap rate spiked on the second shift." |
| 6 | Objection | Hear the reason for a no without talking over it | "We already have internal quality managers." |
| 7 | Next step | Agree one concrete thing with a day and time | "Send it on WhatsApp, call Wednesday at 4." |
| 8 | Close | Wrap up and make sure the record is right | "Chalega, done. Speak on Wednesday." |

## How it's built

```
Browser (React on Vercel)
  ├─ talks to the API for calls, cues and the close check
  └─ runs the Rust rules engine (WebAssembly) for instant, offline suggestions

API (FastAPI on Render)
  ├─ stores calls in Supabase Postgres (SQLite when running locally)
  └─ asks Google Gemini Flash Lite for cues, with rule-based answers as backup
```

- **Frontend:** React 18, Vite, Tailwind, a little TypeScript.
- **Backend:** FastAPI and httpx. No database SDK, just Supabase's REST API.
- **AI:** Gemini Flash Lite by default (Cerebras, Mistral and OpenAI also
  work). Every answer has a 4-second limit. If the model is slow, missing or
  out of quota, the rules answer instead, and `/health` shows why.
- **Rules engine:** the same rules exist in Python (for the API) and Rust (for
  the browser). A test replays about 3,700 cases through both, so they can't
  drift apart.

More detail is in [docs/architecture.md](docs/architecture.md).

## Project layout

```
backend/            FastAPI app
  app/main.py         app setup, health check
  app/routes/         calls, AI help, follow-ups
  app/calls.py        the call store and shared helpers
  app/llm.py          Gemini calls and the rule-based fallbacks
  app/content.py      the eight stages and outcomes
  app/db.py           Supabase and SQLite storage
  tests/              pytest
frontend/           React app
  src/views/          Start call, Live call, Past calls
  src/components/     pieces for each screen (live/, start/, history/)
  src/lib/            helpers: CSV, speech, the Rust engine loader
  src/api.ts          API client, including the offline queue
  src/engine/pkg/     the compiled Rust engine (built by CI)
engine/             Rust rules engine and its parity tests
db/                 schema.sql and migrations/
docs/               architecture notes, video notes, screenshots
```

## Running it locally

You need Python 3.11+ and Node 22.

```bash
# API
cd backend
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # add a Gemini key if you have one
uvicorn app.main:app --reload --port 8000

# App (in a second terminal)
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

Without a Gemini key everything still works on the rule-based answers. Without
Supabase settings, calls are stored in a local SQLite file.

## Settings

Backend settings go in `backend/.env` locally, or in Render's environment.

| Variable | Default | What it does |
|---|---|---|
| `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL` | none | Which AI to use |
| `SUPABASE_URL`, `SUPABASE_KEY` | none | Use Supabase instead of SQLite |
| `SPINDLE_ACCESS_TOKEN` | none | Shared password for the API. Callers enter it once |
| `ALLOWED_ORIGINS` | local dev only | Which websites may call the API |
| `LLM_TIMEOUT_SECONDS` | 4 | Longest wait for an AI answer |
| `AI_RATE_PER_MINUTE` | 30 | AI requests allowed per person per minute |
| `ABANDON_AFTER_MINUTES` | 30 | When an untouched open call is closed |
| `SENTRY_DSN` | none | Optional error tracking (`VITE_SENTRY_DSN` for the app) |

## Database

For a new Supabase project, run `db/schema.sql`. For an existing one, also run
each file in `db/migrations/` once. Until `002_follow_ups.sql` has run,
follow-ups stay hidden and `/health` says so.

## Tests

```bash
cd backend && pytest -q                 # API
cd frontend && npm run lint && npm test # app
cd engine && cargo test                 # Rust engine, including parity
```

GitHub Actions runs all of these on every pull request, builds the Rust engine
to WebAssembly, and runs `npm audit`.

## Deploying

- **Frontend:** Vercel, building from `frontend/`.
- **API:** Render, from `render.yaml`. The free plan sleeps when idle, so the
  first request can take about 30 seconds and the app shows a short "waking
  up" note meanwhile.
- **Database:** Supabase, free tier.

## Author

Athota Yashwanth, Hyderabad. [GitHub](https://github.com/Nitro-Builds-Yash)
