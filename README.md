# treez

A tree company's customer films the tree with a live AI guide. The film fills the owner's pricing table, code calculates the price, and the owner approves it from the video. The quote then goes out by email.

What and why: [docs/PRD.md](docs/PRD.md).

**Start it:** install [uv](https://docs.astral.sh/uv/getting-started/installation/), run `uv run backend/server.py` and open http://localhost:8100. Without a key, the call plays what the AI said and saved in an earlier real call, and the page says so.

**With the real AI:** copy `.env.example` to `.env`, add an OpenAI key, and run `uv run --env-file .env backend/server.py`. A phone needs https: `cloudflared tunnel --url http://127.0.0.1:8100` gives a temporary address.

Dave's code is printed when the backend starts. Tap **I already have a code** and enter it to see his list.

## How it works

1. **Landing page.** Anyone can open it and ask for a quote. We know returning customers by their email.
2. **Private link.** It opens the customer's own lobby. The email has the link, and a code for another device.
3. **Film.** The AI asks for one missing detail at a time, by voice, in Hebrew or English. Code counts how much was collected, out of 100.
4. **Price range.** Code calculates every open question once in its cheapest and once in its most expensive way, with and without a crane. The customer sees both ends as an estimate, and which tree height we counted. There is no range when the height is unknown or the high end is over 3 times the low end.
5. **Dave's list.** Films to review, quotes waiting for his OK, and quotes already sent. A job opens the video, with each AI note at its moment, the answers and the price. He fills what is missing, and approves or changes the price.
6. **Quote.** A PDF goes to the customer's email.

```
phone ── picture and sound (WebRTC) ── OpenAI gpt-live-1.2 ── gpt-6-luna picks answers from the table
  │                                            │
  └── login, video, captions ── backend ── commands, details found ──> checklist ─> price ─> quote
```

The phone never gets the key, and it can't send the model commands.

| File | What it does |
|---|---|
| `backend/server.py` | The customer's side: request, login, filming, sending |
| `backend/owner.py` | Dave's side: films, corrections, approval |
| `backend/login.py` | Who is logged in |
| `backend/call.py`, `backend/prompts.py` | One live call, and what we tell the AI |
| `backend/saved_call.py`, `backend/saved_calls.json` | A call without a key |
| `backend/checklist.py`, `backend/subjects.json` | The details to collect, and the score |
| `backend/decision_table.json`, `backend/questions.py`, `backend/price.py` | The pricing table, what to warn about, the price and the range |
| `backend/quote.py`, `backend/pdf.py`, `backend/business.json` | What the quote says, how it looks, the company's details and rates |
| `backend/mail.py` | Sends an email, or only saves it when there is no mail account |
| `backend/storage.py`, `backend/schema.sql` | Saves and loads; the three tables |
| `page/index.html`, `page/app.js`, `page/call.js`, `page/yard.js` | The customer's screens, the live call, the drawn tree (with [three.js](https://threejs.org), MIT license) |
| `page/owner.html`, `page/owner.js` | Dave's list and one job |
| `tests/` | Rules and the whole flow with a pretend AI; `tests/live/` runs it with the real one |
| `.github/workflows/ci.yml`, `.github/workflows/deploy.yml` | Checks every change and builds a version; deploys a version by hand |
| `deploy/Dockerfile`, `deploy/compose.yaml` | Packs the product; runs it with https and a disk for the videos and the database |

## How the AI is kept in check

- It can only pick answers that the pricing table lists. It never sees or sets a price.
- An uncertain answer becomes "Not sure", which the table prices carefully. Dave must answer it before he can approve.
- A film never proves that there are no wires. Wires that were seen stay, even when the AI is unsure. Dave clears them himself.
- If the guide tells someone to step back, climb or touch, the backend corrects it at once. This is a word check, so it can miss a sentence.

## Privacy and cost

Videos and the database are in `data/` on the computer that runs the backend. Videos are deleted after 30 days, when the backend starts. Picture and sound go to OpenAI during the call. A call costs about $0.07 a minute; one run allows 6 calls of 3 minutes.

**Checks:** `uv run ruff check`, `uv run mypy` and `uv run pytest`. They need no key.

## From merge to live

Every pull request to main is checked, and the tests run the whole flow without a key. Every change on main is checked again and becomes a version, such as `v5`. Deploying is by hand: Actions > Deploy > Run workflow, and type a version. For now the server is a **mock**, a temporary machine of GitHub's.

| In seconds | Measured | On a real server |
|---|---|---|
| CI on the merge: lint, format, types, tests, image, save the version | [55 cold](https://github.com/Amirshrim/treez/actions/runs/52997431664), [47 warm](https://github.com/Amirshrim/treez/actions/runs/52997750327) | same |
| Of these: types; tests; build the image; save it | 6; 4; 16; 13 cold, 1; 4; 12; 6 warm | same |
| [Deploy](https://github.com/Amirshrim/treez/actions/runs/52997873314): download and start. New tables are created, no other migrations | 15 | 10, estimated |
| Health check over https | under 1 | 5, estimated |
| [Rollback](https://github.com/Amirshrim/treez/actions/runs/52997956606): deploy the older version | 16 | 10, estimated |

Caches keep the packages, the type check and the image layers; the last two save the most. GitHub's free plan can't block merging a failing pull request in a private repository.
