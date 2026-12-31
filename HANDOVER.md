# Handover

**Updated:** 2026-12-30 PST

**Current task:** Checkpoint D on `checkpoint-d-ai`, starting with 1.10 (create the quote). Not started. It waits for Ariya's "go".

**Done since last time:**
- Checkpoints A, B, and C are merged into `main` (pull requests 2 and 3)
- C: 1.5 tables, access rules, and the sample gym. 1.15 messy imports. 1.6 session list. 1.7 conflicts. 1.8 swaps. 1.9 price.
- The sample request gives 22 sessions, 3 conflicts, and $2,772, also after the messy bookings file is loaded
- Neon `dev` has its users, `vector`, the tables, and the sample gym
- Ariya approved `langgraph`, and `httpx` in the running app, for checkpoint D

**Tests (December 30):**
- API: 218 passed in Docker. 218 passed on the computer against a brand-new database set up the way GitHub Actions does it. Lint, format, and types are clean.
- Web: format, lint, types, and build pass. The page opens. Its one console error is a missing `favicon.ico`.
- GitHub Actions: both jobs passed on the branch and on `main` after the merge (run 52880915478)

**Choices the docs do not spell out (Ariya to confirm):**
- Swaps to another day try the closest day first, and the earlier day on a tie. The week is Monday to Sunday.
- Import row numbers match the spreadsheet, so the header is row 1
- Dates load as `2027-01-12` or `1/12/2027` (month first). Two-digit years, and times such as `7:00` with no AM or PM, are set aside.
- The migration also takes Alembic's own version table away from `frontdesk_setup`
- The sample's past requests have no quotes yet. They need 1.10.

**Changed from the docs:**
- ROADMAP 1.4 lists Playwright in `ci.yml`. The package arrives in 1.12, so that step is added then.
- Still to confirm from checkpoint A: `@tailwindcss/turbopack`, `cn`, `shadcn`. AGENTS lists them; the ROADMAP package table still lists the PostCSS plugin, `clsx`, and `tailwind-merge`.

**Stuck or needs Ariya:**
- Say "go" for checkpoint D, and confirm the choices above
- Pick the AI provider when 1.16 starts
- pgAdmin: add the local and Neon `dev` connections
- Laptop: clone or pull into `C:\Users\ariya\dev\frontdesk`, set the noreply email, run `scripts/setup.ps1`, make `.env`. Copy the three Neon addresses from the PC with a password manager.
- The Terraform draft of the $1 budget and kill switch is on the local branch `terraform-draft` (PC only, not pushed), for 2.1

**Neon `dev` (December 30):** migration `0001` is applied and the sample gym is loaded, along with both messy sample files. With no gym set, the app sees nothing. The sample request gives the same $2,772 there. `.env` on the PC points at Neon `dev` for all three users. On Neon, `vector` is a trusted extension, so `frontdesk_owner` could create it; locally it cannot. Neon `main` has none of this yet, and needs Ariya's approval first.

**Next step:** Build 1.10 and 1.11, which need no AI, then stop at 1.16 for the provider choice. Before the live demo opens, the import must accept only the bundled sample files.

**AWS (checked December 30):**
- **The $1 budget emails Ariya and sets off the kill switch,** which stops `frontdesk-api` and `frontdesk-worker`. Built December 30 and tested on a stand-in function (`docs/AWS-SETUP.md` section 3).
- **Left for 1.3:** test that AWS Budgets fires it by itself, with a temporary budget, and test it on the real API
- 2.1 must import the budget and the kill switch. The `terraform-draft` branch uses the same names, so applying it without an import would fail.
- The account is AWS's simplified setup (a project). Only `us-east-2` works (`DECISIONS.md`, December 22). Paid plan, $20 AWS spend limit, two-step sign-in on (Ariya). The CLI uses `aws login`.
- The state bucket is made and private, versioned, and encrypted. Made in the console, recorded in `docs/AWS-SETUP.md`.
- Lambda account limit is 10 at once. Creating roles works. Not yet proven: the GitHub sign-in provider.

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
