# Checklist

Run before asking Ariya to approve a checkpoint. Show the real output.

**Commands** (repo root, with `docker compose up --build --watch` running)
1. `docker compose exec api pytest`
2. In `api/`: `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy`
3. In `web/`: `npm run format:check`, `npm run lint`, `npm run typecheck`, `npm run build`
4. Open http://localhost:3000 and check the page by hand

## Before a change is approved

**Tests**
- [ ] All tests pass locally, against the local Docker database only
- [ ] All checks pass in GitHub Actions (from task 1.4)
- [ ] Each new behavior has a test. Each fixed bug has a test that fails without the fix.
- [ ] No test was skipped or weakened
- [ ] AI changes (from task 1.19): saved-response tests pass, and the eval gate shows no drop past the limit

**Rules**
- [ ] Every table and column is in `docs/BACKEND-SCHEMA.md`
- [ ] Every screen, button, and step is in `docs/APP-FLOW.md`
- [ ] Looks follow the current stage of `docs/UI-STYLE.md`
- [ ] No price, rate, or discount number in code
- [ ] No new package outside the approved list in `AGENTS.md`
- [ ] Nothing new that could cost money

**Safety**
- [ ] No secrets, `.env`, state files, or real data in the diff
- [ ] Logs carry no names, contact details, imported rows, or accept tokens
- [ ] Every new view uses `security_invoker`, with a test that one gym cannot see another's numbers
- [ ] Every AWS command run is in `docs/AWS-SETUP.md` (until task 2.1)
- [ ] Every query runs as `frontdesk_app` with the venue set, except demo setup and cleanup

**Docs**
- [ ] `HANDOVER.md` is current, with a real test result
- [ ] Docs the change made out of date are updated in the same commit
- [ ] New choices are in `DECISIONS.md`
- [ ] `docs/RUNBOOK.md` covers any new way to fail

## How to undo

**A commit not yet pushed**
- Keep the changes, drop the commit: `git reset --soft HEAD~1`

**A commit already pushed to a checkpoint branch**
- `git revert <commit>` makes a new commit that undoes it. Never rewrite pushed history.

**A merge into `main`** (Ariya does this, since only Ariya touches `main`)
- Open a pull request that reverts it: `git revert -m 1 <merge-commit>` on a new branch
- Merging that pull request redeploys the old code. From task 2.1 it also runs `terraform apply` with the old infrastructure, so read the Terraform plan before merging.

**A migration**
- Never edit a migration that has run anywhere shared. Write a new migration that reverses it.
- On `dev`: run the reverse migration, or reset `dev` if Ariya agrees
- On `main`: run the reverse migration only after Ariya approves. If data was lost, use Neon's restore window (check the current free-plan limit). Never reset `main`.
- Exact commands are TBD when the migration tool is chosen in task 1.2.

**A bad deploy**
- The deploy rolls the API back by itself when `/api/health` fails. Steps are in `docs/RUNBOOK.md`.
