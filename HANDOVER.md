# Handover

**Updated:** 2026-12-22 PST

**Current task:** Checkpoint B (1.4, then 1.3) on `checkpoint-b-online`, branched from `checkpoint-a-setup` because checkpoint A is not merged into `main` yet. 1.4 is committed. 1.3 starts with the price check.

**Done since last time:**
- Checkpoint A pushed. Ariya said to start building again, taken as approval to start checkpoint B.
- 1.4: `.github/workflows/ci.yml` runs on every push and every pull request to `main`. Two jobs:
  - "API checks": a throwaway Postgres 18 (same image as Docker), our setup SQL, then ruff format, ruff lint, mypy, pytest
  - "Web checks": Prettier, ESLint, tsc, static build
  - Actions pinned to commit IDs. Read-only permissions. A newer push cancels the older run.
- Prettier 3.10.3 added (approved for 1.4) with `npm run format` and `npm run format:check`. It reformatted four web files; no behavior change.

**Tests:** CI steps run on this PC first: a fresh `pgvector/pgvector:pg18` container, the setup SQL through `psql`, then 34 passed, 1 warning (the `httpx2` notice). ruff format, ruff check, mypy clean. Web from `npm ci`: Prettier, ESLint, tsc, build all pass. First GitHub run (51150124046): API checks passed; Web checks failed on the type check (`LayoutProps` missing in a fresh checkout). Fixed with `npm run typecheck` (`next typegen` first), reproduced and re-checked from a clean folder. Waiting for the fix to run on GitHub.

**Changed from the docs:**
- ROADMAP 1.4 lists Playwright in `ci.yml`. The package arrives in 1.12 (AGENTS.md), so the Playwright step is added in 1.12 with the first browser test.
- AGENTS.md command table gained the two format commands and a pointer to `ci.yml` (filling in commands for an approved package)
- Still to confirm from checkpoint A: `@tailwindcss/turbopack`, `cn`, `shadcn`

**Stuck or needs Ariya:**
- OK to push `checkpoint-b-online`, so CI runs for the first time
- Then turn on branch protection for `main` on GitHub, requiring "API checks" and "Web checks" (steps in chat)
- Then OK to open a throwaway pull request with a failing test, to prove the merge is blocked, then close it and delete its branch
- Neon `dev` check and pgAdmin, from checkpoint A
- Laptop: clone or pull into `C:\Users\ariya\dev\frontdesk`, set the noreply email, run `scripts/setup.ps1 -Cloud`, copy `.env.example` to `.env`

**Next step:** 1.3 step 1, the price check (Lambda, CloudFront $0 plan, Neon free limits and three users). Then Ariya creates the Terraform state bucket.

---

## Gotchas

- Code lives in `C:\Users\ariya\dev\frontdesk` on both computers, outside OneDrive. Pull at the start, push at the end.
- `.env` is not in git. When a computer needs a new value, it is listed above.
- After installing a tool, open a new terminal (or restart VS Code) before using it
- Start with `docker compose up --build --watch`. Without `--build`, containers can run old code.
- This repo commits with the GitHub noreply email. That setting lives in each computer's copy of the repo, so on the laptop run once in the repo: `git config user.email "185303038+ryebriscoe@users.noreply.github.com"`
