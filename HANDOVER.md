# Handover

**Updated:** 2026-12-22 PST

**Current task:** Checkpoint B (1.4, then 1.3) on `checkpoint-b-online`, branched from `checkpoint-a-setup` because checkpoint A is not merged into `main` yet. 1.4 is done and pushed. 1.3 step 1 (price check) is done; waiting on Ariya's AWS account steps.

**Done since last time:**
- Checkpoint A pushed. Ariya said to start building again, taken as approval to start checkpoint B.
- 1.4: `.github/workflows/ci.yml` runs on every push and every pull request to `main`. Two jobs:
  - "API checks": a throwaway Postgres 18 (same image as Docker), our setup SQL, then ruff format, ruff lint, mypy, pytest
  - "Web checks": Prettier, ESLint, tsc, static build
  - Actions pinned to commit IDs. Read-only permissions. A newer push cancels the older run.
- Prettier 3.10.3 added (approved for 1.4) with `npm run format` and `npm run format:check`. It reformatted four web files; no behavior change.

**Tests:** CI steps run on this PC first: a fresh `pgvector/pgvector:pg18` container, the setup SQL through `psql`, then 34 passed, 1 warning (the `httpx2` notice). ruff format, ruff check, mypy clean. Web from `npm ci`: Prettier, ESLint, tsc, build all pass. First GitHub run (51150124046): API checks passed; Web checks failed on the type check (`LayoutProps` missing in a fresh checkout). Fixed with `npm run typecheck` (`next typegen` first), reproduced and re-checked from a clean folder. Second run (51150752758): both green. Proof run: pull request #1 with a planted failing test showed API checks failed and merge BLOCKED; after the fix, checks passed and merge CLEAN. Closed without merging, branch deleted.

**Changed from the docs:**
- ROADMAP 1.4 lists Playwright in `ci.yml`. The package arrives in 1.12 (AGENTS.md), so the Playwright step is added in 1.12 with the first browser test.
- AGENTS.md command table gained the two format commands and a pointer to `ci.yml` (filling in commands for an approved package)
- Still to confirm from checkpoint A: `@tailwindcss/turbopack`, `cn`, `shadcn`

**Stuck or needs Ariya:**
- AWS: done so far: account on the Paid plan, $20 AWS spend limit, renamed `frontdesk`, `aws login` works on the PC (region `us-east-2`). Still to do: two-step sign-in on the AWS Builder ID, then the Terraform state bucket.
- Neon `dev` check and pgAdmin, from checkpoint A
- Laptop: clone or pull into `C:\Users\ariya\dev\frontdesk`, set the noreply email, run `scripts/setup.ps1 -Cloud`, copy `.env.example` to `.env`

**Next step:** Ariya creates the state bucket in `us-east-2`. Then the Terraform lesson and the $1 budget and kill switch, applied from the PC.

**AWS account (December 22):** AWS's simplified setup (a project). Only `us-east-2` works, so FrontDesk moved from Oregon to Ohio (DECISIONS, December 22). No root login and no Identity Center: sign-in is the Builder ID, and the CLI uses `aws login`. Read-only tests: all services we need work in `us-east-2`; IAM, CloudFront, and Budgets work. Lambda account limit is 10. Not yet proven: creating roles, the GitHub sign-in provider, and budget actions.

**Price check (1.3 step 1), December 22, 2026:**
- Neon free: 100 CU-hours a month per project, no card, never bills (suspends instead), 500 roles per branch, `set_config(..., true)` works through the pooler. Not confirmed: SQL-created roles through the pooler (test on `dev`).
- Lambda: 1M requests and 400,000 GB-seconds free a month. Ship as a zip, so no ECR.
- CloudFront $0 plan: 1M requests, 100 GB, no overage charges, 5 WAF rules including IP rate limiting, CloudFront Functions included, 5 GB S3 credit, 3 free plans per account. Not eligible while "using AWS Free Tier", so the Paid account plan (DESIGN 17). No Terraform resource found; AWS lists CLI, SDK, and CloudFormation. Not confirmed: a Lambda function URL as an origin.
- Not confirmed: always-free amounts for CloudWatch, SNS, Parameter Store, Budgets. Check before applying.

---

## Gotchas

- Code lives in `C:\Users\ariya\dev\frontdesk` on both computers, outside OneDrive. Pull at the start, push at the end.
- `.env` is not in git. When a computer needs a new value, it is listed above.
- After installing a tool, open a new terminal (or restart VS Code) before using it
- Start with `docker compose up --build --watch`. Without `--build`, containers can run old code.
- This repo commits with the GitHub noreply email. That setting lives in each computer's copy of the repo, so on the laptop run once in the repo: `git config user.email "185303038+ryebriscoe@users.noreply.github.com"`
