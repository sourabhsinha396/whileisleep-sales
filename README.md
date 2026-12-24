# whileisleep sales

Finds customers for a product you sell, worked by your own Claude or ChatGPT.

Your agent chooses the companies and writes. This app says who works there, finds their work email, keeps the drafts,
follow-ups and replies in one list, and remembers who you already wrote to. It also finds Reddit posts and posts on X
worth answering, and YouTube videos that did far better than their channel usually does.

You read every draft and send it yourself. On a paid plan it can also send from your own Gmail address, on a schedule
you approve.

## How it is built

- `backend`: Django with django-ninja, Celery, Postgres and Redis. It holds the API, the MCP server that agents connect
  to (`apps/agents`), and one app each for outreach, sending, Reddit, X, YouTube videos and billing.
- `frontend`: Next.js with React Query and Tailwind.

## Run it

Needs Docker, Node 22 and pnpm.

```sh
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
docker compose --project-directory backend up -d
pnpm --dir frontend install
pnpm --dir frontend dev
```

Open http://localhost:3014. After changing `backend/.env`, run
`docker compose --project-directory backend restart web worker`.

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

The paid plans are sold through Dodo Payments. Put `DODO_API_KEY` in `backend/.env` and run
`manage.py billing_setup --create`, which makes both products and prints the `DODO_PRODUCT_ID` and
`DODO_PRO_PRODUCT_ID` to add. That is Dodo's test mode. For real payments, set
`DODO_BASE_URL=https://live.dodopayments.com` with a live key, and run it again.

Without a key nothing is on sale, and an account can be set to paid in the admin, at http://localhost:8014/admin.

## The legal pages

The privacy, terms and refund pages say who runs the site. A production build of the frontend needs `COMPANY_NAME` and
`COMPANY_EMAIL`, see `frontend/.env.example`. The pages were not written by a lawyer. If you run this for others, have
one read them.

## Connect an agent

```sh
claude mcp add --transport http sales http://localhost:3014/mcp
```

Then type `/mcp` in Claude Code and sign in. Claude and ChatGPT on the web need a public address: set `SITE_URL` in
`backend/.env` to it. `http://localhost:3014/llms.txt` tells an agent how to set itself up.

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
