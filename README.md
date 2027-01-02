# treez

A tree company's customer films the tree with a live AI guide and gets a price range. The company's owner gets the film with a suggested price, and approves it. What and why: [docs/PRD.md](docs/PRD.md).

**Start it:** install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run `uv run backend/server.py`. This one server has two sides, each with its own page:

| | The customer's side | The tree company's side |
|---|---|---|
| Who | Someone who needs a price for a tree | Dave, the owner, or his salesperson |
| Open | http://localhost:8100/?company=dave | http://localhost:8100/owner.html |
| Sign in | Any email. The code is shown on the page | `dave@example.com`. The code is printed in the terminal |
| What they do | Film with the guide, see a price range, send | See the quotes that came in, then approve, edit or call. Or film at the customer's house |
| Page | `page/index.html`, then `page/film.html` | `page/owner.html` |

**Many companies share this one server.** `marcus@example.com` is a second company, with customers at `/?company=ridge`, and a new one joins at `/signup.html`. A customer can ask several companies, and sees all her requests at `/requests.html`.

**Try both sides:** send a film as a customer, then open it as Dave. Without a key, the call plays a saved one, without sound: the AI's words and answers from two real calls, over a sample film made of photos. Dave also starts with two sample jobs written from the owners' calls (T1 02:56, T1 08:49).

**With the real AI:** copy `.env.example` to `.env`, add an OpenAI key, and run `uv run --env-file .env backend/server.py`. A phone needs https: `cloudflared tunnel --url http://127.0.0.1:8100` gives a temporary address.

## How it works

```
customer: landing page ─> code by email ─> film with the live guide ─> height ─> price range ─┐
owner:    a plain film at the house ─> the agent fills the table, or a voice recording ───────┴─> owner's page ─> quote by email

phone ── picture and sound (WebRTC) ── gpt-live-1.2 ── gpt-6-luna picks answers from the table
  └── captions, video ── backend ── call.py or film_check.py ─> checklist.py ─> price.py ─> owner.py ─> quote.py, pdf.py

businesses (link, email, rates, paid until) ──< requests (details, film, answers, price, PDF) >── customers (email)      emails
```

| File | What it does |
|---|---|
| `backend/server.py`, `customers.py`, `my_requests.py` | The customer's side: sign in, film, height, send; her requests to all companies |
| `backend/owner.py`, `visit.py`, `logins.py`, `limits.py` | The owner's side; filming at the customer's house; codes and logins; how much each visitor and company may do |
| `backend/call.py`, `prompts.py`, `saved_call.py` | One live call and what we tell the AI; a call without a key |
| `backend/film_check.py` | The agent that fills the table from a plain film or a voice recording |
| `backend/checklist.py`, `height.py` | What to collect, and the score; the height from steps and angles |
| `backend/decision_table.json`, `questions.py`, `price.py` | The pricing table, its warnings, the price and the range |
| `backend/signup.py`, `payment.py` | A new company signs up at `/signup.html`, free for 30 days, and then pays in a test without money |
| `backend/quote.py`, `pdf.py`, `mail.py`, `businesses.json` | The quote, the emails, and the two example companies |
| `backend/storage.py`, `tables/`, `uploads.py`, `sample_jobs.py` | Saves and loads in SQLite; the tables, and every change to them; films from the phone; the sample jobs |
| `page/` | The pages of both sides; `yard.js` draws the tree with [three.js](https://threejs.org); photos: `photos/CREDITS.md` |
| `tests/` | The rules and the whole flow with a pretend AI; `tests/live/` runs the real one |
| `.github/workflows/`, `deploy/` | Checks, versions and deployment |

## How the AI is kept in check

- **Listed answers only.** The model fills a strict form, and code refuses an answer that isn't in the table. On a visit, a spoken answer counts only if its words are in the transcript. The AI never sets a price.
- **Unsure stays open.** An unsure answer becomes "Not sure", and Dave must answer it before he can approve. A height she guessed stays open for him too. Without any height, the range covers all of them.
- **Wires.** A film never proves that there are none. Dave clears them, or calls the utility.
- **Height.** Never from the AI. The customer counts steps from the trunk and aims the phone at the base and the top, twice; `height.py` calculates a range (assumed step 2.5 ft, error 15%). Offered only when the film shows no wires and a sound trunk. Otherwise she taps one of four heights by eye.
- **Voice.** If the guide says "step back" or "climb", the backend corrects it aloud. This is a word check, so it can miss a sentence.
- **Each company sees only its own.** Every question to the database names the company, and another company's job answers "doesn't exist". `tests/test_companies.py` tries every address with someone else's number, also new ones.
- **Failures.** Starting a call is tried twice more. If a call breaks, the film and the answers so far are kept and can still be sent. If the agent can't check a visit's film, the salesperson records by voice, or answers on the page. A visit shows no price until every question is answered.
- **Getting worse.** We keep the AI's answer next to Dave's, so the share he corrects would show it. Nothing counts that yet.

**Cost:** about 12 cents for a 95-second film, measured. 1,000 companies with 40 films a month (assumption) cost about $4,800 and pay $30,000. The AI stops at 4 uses a day for one film, 10 for one company and 20 for all, about $4.40; `AI_USES_A_DAY` changes that. Films stay in `data/` for 30 days; picture and sound go to OpenAI.

**Many companies at once:** tried with 1,000 made-up companies and 40,000 requests on a 4-core computer. With 110 simulated people on the site, a page or a list usually opened within 20 ms, so one server with SQLite is enough. A real launch still needs a large disk for the films and a mail service instead of Gmail.

## From merge to live

Every pull request to main is checked, and the tests run the whole flow without a key. Every change on main is checked again and becomes a version, such as `v5`. Deploying is by hand: Actions > Deploy > Run workflow, and type a version. One deploy brings up both sides.

**What you see after a deploy:** a green run, and no address to open. For now the server is a **mock**, a temporary machine of GitHub's: it starts the version, checks that the customer's page opens over https, and is deleted. To use the app, start it as above. On a real server, customers would open `https://<domain>/?company=dave` and Dave `https://<domain>/owner.html`.

| In seconds | Measured | On a real server |
|---|---|---|
| CI on the merge: lint, format, types, tests, image, save the version | [55 cold](https://github.com/Amirshrim/treez/actions/runs/52997431664), [47 warm](https://github.com/Amirshrim/treez/actions/runs/52997750327) | same |
| Of these: types; tests; build the image; save it | 6; 4; 16; 13 cold, 1; 4; 12; 6 warm | same |
| [Deploy](https://github.com/Amirshrim/treez/actions/runs/52997873314): download and start. Table changes run once, when the new version starts, after a copy is saved | 15 | 10, estimated |
| Health check over https | under 1 | 5, estimated |
| [Rollback](https://github.com/Amirshrim/treez/actions/runs/52997956606): deploy the older version | 16 | 10, estimated |

Caches keep the packages, the type check and the image layers; the last two save the most. GitHub's free plan can't block merging a failing pull request in a private repository.

## Amir's decisions

- The customer's film replaces the owner's voice recording. The first product, Second Look, had the owner describe the tree; its pricing table and code are reused here.
- A live model that sees and speaks, on OpenAI. The AI tool suggested Gemini, and later recorded sentences.
- The customer sees a price range right after filming. The AI tool had left it out.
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

Started 11:26 on 2026-12-31 (Israel time), about 9 hours so far: 5 on Second Look, 4 on treez. **Cut:** a native iPhone app, booking, real payments. **Breaks first:** the height on real yards, because steps and slopes vary. It hasn't been compared with a known height yet. **Next week:** film real trees with both owners and compare with what they find on site.
