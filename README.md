# treez

A tree company's customer films the tree with a live AI guide, code prices it from the film, and the owner, Dave, approves it from the video. What and why: [docs/PRD.md](docs/PRD.md).

**Start it:** install [uv](https://docs.astral.sh/uv/getting-started/installation/), run `uv run backend/server.py` and open http://localhost:8100. Without a key, the call plays a saved one, without sound: the AI's words and answers from two real calls, over a sample film made of photos. Dave's code is printed at the start: tap **I already have a code** to see his list, with two sample jobs written from the owners' calls (T1 02:56, T1 08:49).

**With the real AI:** copy `.env.example` to `.env`, add an OpenAI key, and run `uv run --env-file .env backend/server.py`. A phone needs https: `cloudflared tunnel --url http://127.0.0.1:8100` gives a temporary address.

## How it works

```
landing page ─> private link ─> film with the live guide ─> price range ─> Dave's list ─> quote by email
                                        │
phone ── picture and sound (WebRTC) ── gpt-live-1.2 ── gpt-6-luna picks answers from the table
  └── captions, video ── backend ── call.py ─> checklist.py ─> price.py ─> owner.py ─> quote.py, pdf.py

customers (email is unique) ──< requests (code, film, the AI's answers, Dave's answers, price, PDF)      emails (what we sent)
```

| File | What it does |
|---|---|
| `backend/server.py`, `owner.py`, `login.py` | The customer's side; Dave's side; who is logged in |
| `backend/call.py`, `prompts.py`, `saved_call.py`, `saved_call.json` | One live call and what we tell the AI; a call without a key |
| `backend/checklist.py`, `checklist.json` | What to collect, and the score |
| `backend/decision_table.json`, `questions.py`, `price.py` | The pricing table, its warnings, the price and the range |
| `backend/quote.py`, `pdf.py`, `mail.py`, `business.json` | The quote, its email, and the company's details and rates |
| `backend/storage.py`, `schema.sql`, `sample_jobs.py`, `sample_jobs.json` | Saves and loads in SQLite; the sample jobs |
| `page/` | The customer's screens (`index.html`, `app.js`, `call.js`; `yard.js` draws the tree with [three.js](https://threejs.org)) and Dave's (`owner.html`, `owner.js`) |
| `tests/` | The rules and the whole flow with a pretend AI; `tests/live/` runs the real one |
| `.github/workflows/`, `deploy/` | Checks, versions and deployment |

## How the AI is kept in check

- **Listed answers only.** The saving model fills a strict form, and `checklist.py` refuses an answer that isn't in the table. The AI never sees or sets a price.
- **Unsure stays open.** An unsure answer becomes "Not sure", and Dave must answer it before he can approve. The height is a guess, so the customer sees which height the range counted.
- **Wires.** A film never proves that there are none. Dave clears them, or calls the utility.
- **Voice.** If the guide says "step back" or "climb", the backend corrects it aloud. This is a word check, so it can miss a sentence.
- **Failures.** Starting a call is tried twice more. If the call breaks, the film and the answers so far are kept and can still be sent.
- **Getting worse.** We keep the AI's answer next to Dave's, so the share he corrects would show it. Nothing counts that yet.

**Cost:** about 12 cents for a 95-second film, measured. 1,000 companies with 40 films a month (assumption) cost about $4,800 and pay $30,000. That needs a login per company, more than one call at a time, Postgres, and a store for films. Now one run allows 6 calls of 3 minutes. Films stay in `data/` for 30 days; picture and sound go to OpenAI.

## From merge to live

1. **Every pull request to main** is checked: lint, format, types, tests, and the image must build. The tests run the whole flow without a key.
2. **Every change on main** is checked again. If it passes, the image is saved as a new version, such as `v7`.
3. **Deploying is by hand:** Actions > Deploy > Run workflow, and type a version. It starts that image and checks that it answers. To roll back, deploy an older version. For now the server is a **mock**, a temporary machine of GitHub's.

| Step, in seconds | [Cold cache](https://github.com/Amirshrim/treez/actions/runs/52994878937/attempts/1) | [Warm cache](https://github.com/Amirshrim/treez/actions/runs/52994878937/attempts/2) | On a real server |
|---|---|---|---|
| Lint, format and types | 10 | 1 | same |
| Tests | 6 | 6 | same |
| Build the image | 12 | 18 | same |
| **Whole CI run**, with setup | **48** | **37** | same |
| Deploy; health check; rollback | | | 10; 5; 10, estimated |

The type check's cache saves most, 9 seconds. Caching the packages saves about 1. The image build varies from run to run. A failing pull request shows red, but GitHub's free plan can't block merging it in a private repository.

## Amir's decisions

- The customer's film replaces the owner's voice recording. The first product, Second Look, had the owner describe the tree; its pricing table and code are reused here.
- A live model that sees and speaks, on OpenAI. The AI tool suggested Gemini, and later recorded sentences.
- The customer sees a price range before Dave does. The AI tool had left it out.
- Dave approves from the video with the AI's notes on it, also for a removal.

## Tools and review log

Claude Code, as separate agents: product, PRD, pipeline, and one that runs the real model on Amir's Mac.

| What the AI got wrong | How it was caught | Fix |
|---|---|---|
| Its "live" guide played recorded sentences | Amir, asking what the recordings were | `fca51a7` |
| The guide's voice was silent in his browser | Amir, filming a plant in his office | `fca51a7` |
| After the film, the customer saw no price range | Amir, testing on his iPhone | `fca51a7` |
| The guide said 15 meters, and 60 to 80 ft was saved | An agent, reading a real call | `ba36f88` |
| The customer saw up to $5,100, and Dave's first price was $5,320 | An agent, comparing the two pages | `3d63795` |
| An answer given just before Finish was lost | An agent, comparing the log with Dave's page | `ec694a0` |

The first three were in prototypes, before this repository's first commit.

## Time and what's next

Started 11:26 on 2026-12-31 (Israel time), about 7 hours so far: 5 on Second Look, 2 on treez. **Cut:** a native iPhone app, booking, payments. **Breaks first:** the height, because the same film gave two different ones. **Next week:** film real trees with both owners and compare with what they find on site.
