# treez

A tree company's customer films the tree with a live AI guide and sees a price range. The owner gets the film with a suggested price, and approves it. What and why: [docs/PRD.md](docs/PRD.md).

**Start:** install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run `uv run backend/server.py`. No key is needed: the call plays a saved one.

| | Customer | Owner (Dave) |
|---|---|---|
| Open | http://localhost:8100/?company=dave | http://localhost:8100/owner.html |
| Sign in | any email; the code is on the page | `dave@example.com`; the code is in the terminal |
| Then | film, see a range, send | approve, edit, call, or film at the customer's house |

Dave starts with two jobs from the owners' calls (T1 02:56, T1 08:49). A new company joins at `/signup.html`.
**Real AI:** copy `.env.example` to `.env`, add an OpenAI key, and run `uv run --env-file .env backend/server.py`. A phone needs https: `cloudflared tunnel --url http://127.0.0.1:8100`.

## Architecture and data

```
phone ── picture, sound ── gpt-live-1.2 (talks) ── gpt-6-luna (picks answers from the table)
  └── captions, film ── server ── call.py or film_check.py ─> checklist.py ─> price.py ─> owner.py ─> quote.py
SQLite: businesses (link, rates) ──< requests (film, answers, price, PDF) >── customers (email)
```

| Where | What | Language |
|---|---|---|
| `backend/server.py`, `customers.py`, `my_requests.py` | The customer's side | Python |
| `backend/owner.py`, `visit.py`, `signup.py`, `payment.py` | The company's side: quotes, visits, sign-up, test payment | Python |
| `backend/call.py`, `prompts.py`, `film_check.py`, `saved_call.py` | The live call, what we tell the AI, the check of a visit's film, a call without a key | Python |
| `backend/checklist.py`, `height.py`, `questions.py`, `price.py` | Answers, score, height and price, from `decision_table.json` | Python, JSON |
| `backend/quote.py`, `pdf.py`, `mail.py` | The quote and the emails | Python |
| `backend/storage.py`, `tables/`, `logins.py`, `limits.py`, `uploads.py` | The database, codes, limits, films | Python, SQL |
| `page/` | The pages of both sides | HTML, CSS, JavaScript |
| `tests/` | Rules and the whole flow with a pretend AI; `tests/live/` uses the real one | Python |
| `.github/workflows/`, `deploy/` | Checks, versions, deployment | YAML, Dockerfile |

## How the AI is kept in check

- **Listed answers only.** The model fills a strict form, and code refuses an answer that isn't in the table. The AI never sets a price or a height.
- **Unsure stays open.** Dave must answer it before he can approve. A film never proves that there are no wires: Dave clears them.
- **Failures.** Starting a call is tried twice more. If the AI isn't available, she films without the guide and can still send. If a call breaks, the film and the answers so far are kept.
- **Safety.** If the guide says "step back" or "climb", the server corrects it aloud. This is a word check, so it can miss a sentence.
- **Saved responses.** `saved_call.json` holds words and answers from two real calls. CI runs the whole flow on them.
- **Getting worse.** We keep the AI's answer next to Dave's, so the share he corrects would show it. Nothing counts that yet.

**Cost:** about 12 cents for a 95-second film, measured. **At 1,000 companies** with 40 films a month (assumption): about $4,800 a month, against $30,000 in payments. One server with SQLite was enough in a simulation of that size. It would need a large disk, a mail service instead of Gmail, and a higher daily AI limit (now 20 uses, about $4.40).

## From merge to live

Every push is checked. Every change on main also becomes a version. Deploying is by hand: Actions > Deploy > Run workflow. The server is a **mock**, a temporary machine of GitHub's, so nothing goes live.

| Step, in seconds | Time | |
|---|---|---|
| CI on the merge, whole run | [41 warm](https://github.com/Amirshrim/treez/actions/runs/53300164844), [55 cold](https://github.com/Amirshrim/treez/actions/runs/52997431664) | measured |
| Install; lint and format; types; tests | 2; 1; under 1; 14 warm. 2; under 1; 6; 4 cold | measured |
| Build the image; push it | 11; 5 warm. 16; 13 cold | measured |
| [Deploy](https://github.com/Amirshrim/treez/actions/runs/53300922954): download; start, with table changes | 10; 3 on the mock. About the same on a real server | measured; estimated |
| Health check over https | under 1 on the mock, 5 on a real server | measured; estimated |
| [Rollback](https://github.com/Amirshrim/treez/actions/runs/53301021359): deploy the older version | 13 on the mock, 10 on a real server | measured; estimated |

The cold run is the first one, when there were fewer tests. Most of the time goes to the tests and the image. Caches keep the packages, the type check and the image layers. GitHub's free plan can't block merging a failing pull request in a private repository.

## Amir's decisions

- The customer's film replaces the owner's voice recording of Second Look, the first product. Its pricing table is reused.
- A live model that sees and speaks, on OpenAI. The AI tool suggested Gemini, and later recorded sentences.
- The customer sees a price range right after filming. The AI tool had left it out.
- Dave approves from the video with the AI's notes on it, also for a removal.

## Tools and review log

Claude Code, as separate agents: product, PRD, pipeline, review, and one that runs the real model on Amir's Mac.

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

Started 11:26 on 2026-12-31 (Israel time), about 9 hours so far: 5 on Second Look, 4 on treez. **Cut:** a native iPhone app, booking, real payments. **Breaks first:** the height, because steps and slopes vary. **Next week:** film real trees with both owners and compare with what they find on site.
