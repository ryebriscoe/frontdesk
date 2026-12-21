# Handover

**Updated:** 2026-12-21 14:40 PST

**Current task:** Checkpoint A (1.1 to 1.2) built on `checkpoint-a-setup`. Waiting for Ariya to try it, and for the Neon `dev` check, which only Ariya can set up.

**Done since last time:**
- 1.1: project files, doc fixes, plan and packages approved. Repo on GitHub with the noreply email.
- 1.2: `docker compose up --build --watch` starts Postgres 18 (with pgvector), the FastAPI API, and the Next.js web app. The page shows whether the API and database are connected.
- `/api/health` checks the database and reuses its answer for 30 seconds. JSON logs with a request ID from the browser through the API, masking emails, phone numbers, and accept tokens.
- Local database creates the three users and two databases (`frontdesk`, `frontdesk_test`). Tests refuse any other database.
- Exact versions in `docs/DESIGN.md` section 18. Commands in `AGENTS.md`.
- Ariya's `scripts/setup.ps1` committed as written

**Tests:** 34 passed, 1 warning (Starlette suggests `httpx2`, not approved, not added). ruff, mypy, eslint, tsc, and the static build all pass. Checked in a browser: connected, and with the database stopped, the error message, request ID, and "Check again", then recovery once the database was back.

**Changed from the docs:** Next.js 16 uses `@tailwindcss/turbopack` instead of the PostCSS plugin. shadcn added `cn` (its replacement for `clsx` and `tailwind-merge`) and `shadcn` (for its base CSS). Both are noted in `AGENTS.md` for Ariya to confirm.

**Stuck or needs Ariya:**
- Neon: project `frontdesk` in AWS US West 2 (Oregon), Postgres 18, a `dev` branch, and a role `frontdesk_app` on it. Put the dev branch's pooled URL in `.env` as `DATABASE_URL`, restart, and the page should say connected.
- pgAdmin: add the local database (details in chat) and Neon `dev`
- Push `checkpoint-a-setup`
- Laptop: pull, check Docker Desktop runs, run `scripts/setup.ps1 -Cloud`, copy `.env.example` to `.env`
- Restart VS Code so it sees the new tools, and pick `api/.venv` as the Python interpreter

**Next step:** After Ariya approves checkpoint A: checkpoint B, task 1.4 (checks on every push), then 1.3 (online), starting with the price check.

---

## Gotchas

- Code lives in `C:\Users\ariya\dev\frontdesk` on both computers, outside OneDrive. Pull at the start, push at the end.
- `.env` is not in git. When a computer needs a new value, it is listed above.
- After installing a tool, open a new terminal (or restart VS Code) before using it
- Start with `docker compose up --build --watch`. Without `--build`, containers can run old code.
- This repo commits with the GitHub noreply email. That setting lives in each computer's copy of the repo, so on the laptop run once in the repo: `git config user.email "185303038+ryebriscoe@users.noreply.github.com"`
