# FrontDesk

FrontDesk runs court rentals for gyms. A coach writes "Tuesdays and Thursdays 6 to 8pm, Jan 12 through Mar 25, full court, what would that cost?" FrontDesk checks every date, finds conflicts and swaps, prices it from the gym's own rates, and drafts a reply that the owner approves with one tap.

The design in one line: **the AI proposes, code checks, the owner decides, the database enforces.**

**Status:** early. The web app, API, and database run locally, and every push is checked. The first release is being built: reading any request, sourced replies from an agent, messy data import, AI evals, and a live demo. Nothing is live yet. Results, a diagram, and screenshots will be added once there are real ones to show.

## Run it locally

Needs Docker Desktop. On Windows, `scripts/setup.ps1` checks and installs every tool this project uses.

```
cp .env.example .env
docker compose up --build --watch
```

Then open http://localhost:3000. The page says whether the web app, API, and database are connected.

Run the API tests:

```
docker compose exec api pytest
```

## Stack

Next.js (static export) and TypeScript for the web, Python and FastAPI for the API, PostgreSQL 18 with pgvector. Planned: LangGraph for the AI steps, AWS (S3, CloudFront, Lambda), and Neon for the hosted database. Terraform comes after the first release.

## Docs

- [What to build](docs/PRD.md)
- [How it works](docs/DESIGN.md)
- [Screens](docs/APP-FLOW.md) and [style](docs/UI-STYLE.md)
- [Tables](docs/BACKEND-SCHEMA.md)
- [Roadmap](ROADMAP.md) and [decisions](DECISIONS.md)
