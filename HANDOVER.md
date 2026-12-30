# Handover

**Updated:** 2026-12-30 PST

**Current task:** Merge checkpoints A and B into `main` (Ariya), then checkpoint C on a new branch, `checkpoint-c-data-and-core-logic`. C waits for Ariya's "go" and for approval of `docs/BACKEND-SCHEMA.md` Draft 2 and `docs/APP-FLOW.md` Draft 2.

**Done since last time:**
- The first release grew (`DECISIONS.md`, December 30). The doc changes are applied: 10 docs and `.env.example`. One clash, in `DECISIONS.md`: the Ohio entry and the December 30 entry both went at the top. Both are kept.
- 1.1, 1.2, and 1.4 are built and on `checkpoint-b-online`. That branch already contains all of `checkpoint-a-setup`. Neither is merged.
- 1.3 is not done, and moved to checkpoint E. Done early: the price check (below), the AWS account setup, and the state bucket for 2.1.

**Tests:**
- GitHub Actions: the last run on `checkpoint-b-online` (51150752758, December 22) passed both jobs. It covers `a09373c`. Later commits change docs only and have not been pushed.
- Pull request 1, the throwaway test: closed without merging, branch deleted. It showed BLOCKED with a failing API test.
- Branch protection on `main`: on. It needs a pull request and a passing "API checks". **"Web checks" is not required**, so a failing web check would not block a merge.
- Draft 2 schema, run in a throwaway Postgres 18 container on December 30: the 23 tables for 1.5 load, and so do all 26 with the policy tables. Deleting a gym leaves no rows in the tables tried. Three problems found and fixed in the doc the same day. Run again after the fix, as a 1.5 part and a 1.17 part: both load, one gym sees only its own rows, and no gym set shows nothing.
- The API and web tests were not run again on December 30. No code changed.

**Changed from the docs:**
- ROADMAP 1.4 lists Playwright in `ci.yml`. The package arrives in 1.12, so that step is added then.
- Still to confirm from checkpoint A: `@tailwindcss/turbopack`, `cn`, `shadcn`. AGENTS lists them; the ROADMAP package table still lists the PostCSS plugin, `clsx`, and `tailwind-merge`.

**Stuck or needs Ariya:**
- Approve the two Draft 2 docs, and `langgraph` and `httpx` at run time for checkpoint D
- Add "Web checks" to the `protect main` ruleset, then push and merge A and B
- Neon `dev`: only `frontdesk_app` has been created there. Migrations and the seed also need `frontdesk_owner`, `frontdesk_setup`, and the `vector` extension. SQL comes in 1.5.
- pgAdmin: add the local and Neon `dev` connections
- Laptop: clone or pull into `C:\Users\ariya\dev\frontdesk`, set the noreply email, run `scripts/setup.ps1`, make `.env`
- The Terraform draft of the $1 budget and kill switch is on the local branch `terraform-draft` (PC only, not pushed), for 2.1. 1.3 can reuse its `infra/kill_switch/`.

**Neon `dev` check:** done December 22. The app ran against Neon `dev`, `/api/health` answered ok, and Ariya saw the page say everything is connected. Auto-delete on `dev` is off (Ariya).

**Next step:** Ariya merges A and B. For 1.5: `db/init/` and `ci.yml` must create `vector`. For 1.6: pass "today" in, because the sample starts January 12, 2027.

**AWS (checked December 30):**
- **The $1 budget alert is on** (`frontdesk-monthly`, created and checked December 30, recorded in `docs/AWS-SETUP.md`). It emails Ariya and stops nothing.
- **No kill switch yet.** It must exist before the first deploy (1.3). The December 22 Terraform apply did not reach this account.
- 2.1 must import this budget. The `terraform-draft` branch uses the same name, so applying it without an import would fail.
- The account is AWS's simplified setup (a project). Only `us-east-2` works (`DECISIONS.md`, December 22). Paid plan, $20 AWS spend limit, two-step sign-in on (Ariya). The CLI uses `aws login`.
- The state bucket is made and private, versioned, and encrypted. Made in the console, recorded in `docs/AWS-SETUP.md`.
- Lambda account limit is 10 at once. Not yet proven: creating roles and the GitHub sign-in provider.

**Price check (December 22, check again in 1.3):**
- Neon free: 100 CU-hours a month per project, no card, never bills (suspends instead), 500 roles per branch. `set_config(..., true)` works through the pooler, and so do users created with SQL.
- Lambda: 1M requests and 400,000 GB-seconds free a month. Ship as a zip, so no ECR.
- CloudFront $0 plan: 1M requests, 100 GB, no overage charges, 5 WAF rules including IP rate limiting, CloudFront Functions included, 5 GB S3 credit. Needs the Paid account plan. No Terraform resource found, which matters for 2.1. Not confirmed: a Lambda function URL as an origin.
- Budgets with alerts are free. SNS: first 1M requests a month free. CloudWatch Logs: 5 GB free. Not checked: Parameter Store.

---

## Gotchas

- Code lives in `C:\Users\ariya\dev\frontdesk` on both computers, outside OneDrive. Pull at the start, push at the end.
- `.env` is not in git. When a computer needs a new value, it is listed above.
- After installing a tool, open a new terminal (or restart VS Code) before using it
- Start with `docker compose up --build --watch`. Without `--build`, containers can run old code.
- This repo commits with the GitHub noreply email. That setting lives in each computer's copy of the repo, so on the laptop run once in the repo: `git config user.email "185303038+ryebriscoe@users.noreply.github.com"`
