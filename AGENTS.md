# For the agent working in this repository

whileisleep sales helps a person's own agent find customers: the agent picks companies and writes, the app says who
works there, finds their work email and keeps the drafts. The README says the rest.

## When someone says "set this up"

Do these in order. Say what each step will do before you do it. Never ask for a password or a key in chat, and never
type one: keys go into `backend/.env` by the person's own hand.

1. **Check what's installed.** Run `docker --version`, `docker compose version`, `node --version` and `pnpm --version`.
   It needs Docker running, Node 22 or newer, and pnpm. If one is missing, say which and how to get it, then stop until
   they have it. Don't install system software yourself.
2. **Make the settings files**, only where they don't exist yet. Never overwrite one that's there.
   - `backend/.env` from `backend/.env.example`
   - `frontend/.env` from `frontend/.env.example`
3. **Start the backend.** `docker compose --project-directory backend up -d`. It builds, migrates the database and
   starts the API on port 8014. Wait until `curl http://127.0.0.1:8014/api/health` answers. If it doesn't within two
   minutes, read `docker compose --project-directory backend logs web` and say what it shows.
4. **Start the frontend.** `pnpm --dir frontend install`, then `pnpm --dir frontend dev` as a background task. It's
   ready when http://localhost:3014 answers.
5. **Ask them to make an account** at http://localhost:3014/signup. Without a mail key there's no confirmation email
   to wait for. They choose the password; you don't see it.
6. **Connect yourself.**
   - Claude Code: `claude mcp add --transport http sales http://localhost:3014/mcp`, then ask them to type `/mcp`,
     choose `sales` and sign in.
   - Codex: `codex mcp add sales --url http://localhost:3014/mcp`, then `codex mcp login sales`.
   - Anything else: http://localhost:3014/llms.txt says how.
7. **Say what works now and what a key would add.** With no keys it runs, and finds only the addresses a company
   publishes on its own site. The table under "Keys" in the README says what each key turns on. Offer the two that
   matter most first: `ICYPEAS_API_KEY` (people at companies and their work email) and `REOON_API_KEY` (checks an
   address exists). After they edit `backend/.env`, run
   `docker compose --project-directory backend restart web worker`.
8. **Finish with one line:** the address of the app, and that they can now ask you to find customers.

Ports 3014, 8014 and 5446 must be free. If one is taken, say what holds it and ask before stopping anything.

## When you change the code

- Backend: `cd backend && uv run pytest`. Lint with `uv run ruff check .`.
  Tests use SQLite in memory. Before a release run them on Postgres too, with `TEST_POSTGRES=1` set.
  If they start slowly, `uv sync --compile-bytecode` once compiles the libraries.
- Frontend: `cd frontend && pnpm lint && pnpm test`.
- Words people read are short and plain. Don't add a box that explains what another page already says.
- A person who said no is never written to again: don't weaken `check_before_writing` or the do-not-contact list.
