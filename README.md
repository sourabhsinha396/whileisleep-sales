<p align="center">
  <img src="frontend/public/brand/logo.png" alt="whileisleep sales" width="88">
</p>

<h1 align="center">whileisleep sales</h1>

<p align="center"><strong>Find customers with the Claude or ChatGPT you already pay for. No API key, no AI bill.</strong></p>

<p align="center">
Your agent picks the companies and writes the emails. This app tells it who works there, finds their work email,
and keeps the drafts, follow-ups and replies in one list. You read every draft and press send.
</p>

<p align="center">
  <a href="LICENSE"><img alt="Licence: MIT" src="https://img.shields.io/badge/licence-MIT-3b5bdb"></a>
  <img alt="Works with any agent that speaks MCP" src="https://img.shields.io/badge/works%20with-Claude%20%C2%B7%20ChatGPT%20%C2%B7%20Codex%20%C2%B7%20Cursor-3b5bdb">
</p>

<p align="center">
  <img src="docs/screenshots/leads.png" alt="You ask your agent for people who need your support tool. It answers with 3 leads, each with a name, a role, the reason they were picked, and a found work email." width="820">
</p>

<sub>The people and companies in the pictures are invented.</sub>

## No AI bill

The thinking is done by the agent you already have: Claude, ChatGPT, Codex, Cursor, Gemini CLI, Grok, Mistral, or any
other that can use an MCP server. It signs in through your browser, so there's no key to copy and nothing billed per
token.

| | |
|---|---|
| Choosing companies and writing emails | your own agent, on the plan you already pay for |
| Who works there, and their work email | this app |
| Who you already wrote to, and who said no | this app, so nobody is written to twice |
| Sending | you, one draft at a time. On a paid plan, from your own Gmail on a schedule you approve |

It also finds Reddit posts and posts on X worth answering, and YouTube videos that did far better than their channel
usually does.

## Connect your agent

<p align="center">
  <img src="docs/screenshots/connect.png" alt="You tell your agent to help you find customers and read llms.txt. It reads the guide, signs in through your browser, and reads what you sell." width="820">
</p>

Tell your agent: **"Help me find customers. Read http://localhost:3014/llms.txt"**. It adds the connection itself and
asks you to sign in. Or add it by hand in Claude Code:

```sh
claude mcp add --transport http sales http://localhost:3014/mcp
```

Then type `/mcp` and sign in. Claude and ChatGPT on the web need a public address: set `SITE_URL` in `backend/.env` to
it.

## Run it

Needs Docker, Node 22 and pnpm.

**With an agent:** clone this repository, open it in Claude Code or Codex, and say **"set this up"**. It follows
[AGENTS.md](AGENTS.md): checks what's installed, starts everything, and connects itself.

**By hand:**

```sh
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
docker compose --project-directory backend up -d
pnpm --dir frontend install
pnpm --dir frontend dev
```

Open http://localhost:3014. After changing `backend/.env`, run
`docker compose --project-directory backend restart web worker`.

## How it is built

- `backend`: Django with django-ninja, Celery, Postgres and Redis. It holds the API, the MCP server that agents connect
  to (`apps/agents`), and one app each for outreach, sending, Reddit, X, YouTube videos and billing.
- `frontend`: Next.js with React Query and Tailwind.

## Keys

Everything runs without keys, but finds little. Each key in `backend/.env` turns on one part:

| Key | What it does | Without it |
|---|---|---|
| `OPENROUTER_API_KEY` | Reads a new account's website, chooses people and posts, writes drafts | Matching by shared words, and no drafts |
| `ICYPEAS_API_KEY` | Finds people at companies, and their work email | Only addresses a company publishes on its site |
| `REOON_API_KEY` | Checks that a guessed address exists | Those addresses aren't checked, and autopilot won't send to them |
| `YOUTUBE_API_KEY` | Searches YouTube, with the YouTube Data API turned on | No videos |
| `APIFY_API_KEY` | Reads subreddits | No Reddit posts |
| `X_BEARER_TOKEN` | Finds posts on X | No X posts |
| `BREVO_API_KEY`, `MAIL_FROM` | Account emails, such as resetting a password | `docker compose --project-directory backend logs worker` shows each email |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Lets people send from their own Gmail | No sending, people copy their emails |

These are the keys of whoever runs the site, and pay for what accounts on a plan do. People who use the site can also
add their own keys, in Settings under Keys. What runs on someone's own key takes none of their credits.

Production also needs `SECRET_KEY`, `ALLOWED_HOSTS`, `ENCRYPTION_KEYS` and `REDIS_URL`, and refuses to start without
them. `ENCRYPTION_KEYS` protects stored keys and mail permissions: see `backend/config/encryption.py`.

## Payments

The paid plan is sold through Dodo Payments. Put `DODO_API_KEY` in `backend/.env` and run
`manage.py billing_setup --create`, which makes the product and prints the `DODO_PRODUCT_ID` to add. That is Dodo's test mode. For real payments, set
`DODO_BASE_URL=https://live.dodopayments.com` with a live key, and run it again.

Without a key nothing is on sale, and an account can be set to paid in the admin, at http://localhost:8014/admin.

## The legal pages

The privacy, terms and refund pages say who runs the site. A production build of the frontend needs `COMPANY_NAME` and
`COMPANY_EMAIL`, see `frontend/.env.example`. The pages were not written by a lawyer. If you run this for others, have
one read them.

## Test it

```sh
cd backend && uv run pytest
cd frontend && pnpm lint && pnpm test
```

## Look after it

```sh
cd backend
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py forget_person someone@company.com
```

`forget_person` is for someone who asked to be removed: it deletes their address or site from every account, for good.

## Licence

MIT, see [LICENSE](LICENSE).
