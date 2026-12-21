# Handover

**Updated:** 2026-12-21 14:20 PST

**Current task:** 1.1 done. Step 2 plan for milestone 1 written in `ROADMAP.md`, waiting for Ariya's approval.

**Done since last time:**
- Step 1 review approved. Project files added: `AGENTS.md`, `CLAUDE.md`, `HANDOVER.md`, `CHECKLIST.md`, `MENTAL-MODEL.md`, `.env.example`, `docs/RUNBOOK.md`, `.gitattributes`
- Doc fixes from the review, and five new entries in `DECISIONS.md` (December 21)
- Git repo created: one empty commit on `main`, work on `checkpoint-a-setup`
- This computer (PC): Terraform 1.17.3 and AWS CLI 2.44.5 installed. Docker Desktop 29.10.2 was already installed and running.

**Tests:** None yet. No code exists.

**Changed from the docs:** `API_URL` renamed `NEXT_PUBLIC_API_URL`. Sample dates shift by whole weeks in the demo. Sample gym loads onto `main` by an insert-only command. Swap step, tie, and rounding rules added. Protection before task 1.13 defined. All in `DECISIONS.md`, December 21.

**Stuck or needs Ariya:**
- Approve the milestone 1 plan and package list in `ROADMAP.md`
- Approve pushing `main` and `checkpoint-a-setup` to GitHub
- Other computer: pull, then install Terraform and the AWS CLI, and check Docker Desktop runs
- Neon account and a `dev` branch, before checkpoint A ends
- Restart VS Code so its terminal sees the new PATH

**Next step:** Build task 1.2 on `checkpoint-a-setup` once the plan is approved.

---

## Gotchas

- Code lives in `C:\Users\ariya\dev\frontdesk` on both computers, outside OneDrive. Pull at the start, push at the end.
- `.env` is not in git. When a computer needs a new value, it is listed above.
- After installing a tool, open a new terminal (or restart VS Code) before using it
