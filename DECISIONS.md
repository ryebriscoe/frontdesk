# FrontDesk Decisions

Newest at the top. Add one whenever a main choice is made or changed. Prices and limits were checked in December 2026 and can change.

## December 22, 2026

Approved by Ariya.

### Region: Ohio (`us-east-2`), not Oregon
- **Why:** the AWS account was created in AWS's simplified setup (a "project"), which allows only its own region, `us-east-2`. Tested with read-only calls on December 22: in `us-west-2`, Lambda, S3, Parameter Store, CloudWatch, Logs, and SNS were all denied by an AWS-managed service control policy. In `us-east-2` all worked, as did the global services (IAM, CloudFront, Budgets).
- **Cost of this choice:** about 50 ms more per API call for West Coast visitors. Pages come from CloudFront locations near each visitor, and Lambda and Neon sit in the same region, so database calls are unchanged.
- **What lost:** Oregon, which needed either "Activate advanced features" (cannot be undone, removes the spend limit, and AWS's pages do not confirm it opens Oregon) or a second, standard AWS account
- **Also from this setup:** no root login and no IAM Identity Center. Ariya signs in with an AWS Builder ID; the CLI and Terraform use `aws login` (short-lived credentials, no stored keys). AWS's own $20 monthly spend limit stays on as a backstop behind our $1 budget and kill switch. Lambda's account limit is 10 at once, so it is the cap until AWS raises it.
- **Change it if:** a gym needs its data in a set place, or AWS opens other regions for project accounts

## December 21, 2026

Answers to the step 1 review, approved by Ariya.

### Protection before per-visitor limits
- **Why:** the master prompt wants rate limits from the first deploy, but they arrive in task 1.13. At task 1.3 the live API has only `/api/health`.
- **How:** a Lambda limit, the CloudFront plan's rate rule if it has one, and a health check that reuses its database result for 30 seconds so it cannot keep Neon awake
- **What lost:** moving the Postgres rate limiter into 1.3 (its table only arrives in 1.5)

### The sample gym reaches the live database by a load command
- **Why:** the demo needs the template gym on `main`, and resets and seeds are never allowed there
- **How:** insert or update by fixed IDs, never delete. Runs after migrations, `dev` first, `main` after approval.
- **What lost:** running the seed on `main` (it can wipe data), or putting gym data inside a migration (it changes often)

### Demo dates shift by whole weeks
- **Why:** fixed 2027 dates turn into past dates within weeks. Whole weeks keep the weekdays, so the demo always shows 22 sessions, 3 conflicts, and $2,772.
- **What lost:** always picking a season that crosses a time change (can be months away). Daylight saving is proven by tests on the fixed 2027 dates instead.

### One empty commit on `main`
- **Why:** an empty repo has no `main` for checkpoint branches to start from. This is the only commit made directly on `main`.

### Swap and rounding details
- Swap times are tried in 30 minute steps, and the earlier of two equally close times wins
- Until step 2 adds a court size, a suitable space is a different active space made of the same number of units
- Rounding is half up to the cent, once per session and once per percent discount
- **Why:** the docs did not say, and the same input must always give the same answer

### Smaller fixes
- `API_URL` becomes `NEXT_PUBLIC_API_URL`, because a static Next.js build only includes settings with that prefix
- One CloudFront Function serves all addresses with an ID in them: `/requests/{id}`, `/runs/{id}`, `/accept/{token}`
- The stage 1 theme file also sets control heights, so the template meets the 48 tall rule

## December 20, 2026

### Web app: S3 and CloudFront (replaces Vercel)
- **Why:** FrontDesk may become a real product, and Vercel's free plan is for personal projects only. A private S3 bucket behind CloudFront is the standard AWS way to host a site. The CloudFront flat-rate Free plan is $0 with no overage charges, and includes a firewall and DDoS protection.
- **What lost:** Vercel (made for Next.js, but $20 a month once commercial), Amplify Hosting (the same parts hidden, and not a capped $0), a public S3 website (bucket open to the internet, no HTTPS on a domain)
- **Cost of this choice:** Next.js runs as plain files with no server rendering. Coach links need a CloudFront Function, and Google sign-in goes through the API.

### AWS setup: Terraform (replaces SAM)
- **Why:** the most widely used infrastructure-as-code tool, and it works with any cloud. Ariya wants to learn what most companies use.
- **What lost:** AWS SAM (simplest for Lambda, but AWS only), AWS CDK (real code like Python, but AWS only and builds CloudFormation underneath)
- **Cost of this choice:** a state file to look after, kept in S3 with locking

### Spending: $0, with a $1 kill switch
- **Why:** free until the product works
- **How:** only always-free services and $0 plans, one $1 budget alert, and a function that stops both Lambdas when it fires
- **What lost:** a $5 second alert (not needed with the kill switch), the AWS Free account plan (cannot be charged, but closes after 6 months and cannot use the $0 CloudFront plan)

### Databases: local for tests, Neon for shared work
- **Why:** both computers see the same data on the Neon `dev` branch, and automated tests stay fast and safe on a local copy they can wipe
- **What lost:** one shared database for everything (tests on one computer would erase data the other is using, and use up Neon's free compute hours), local only (no shared data)

### Code outside OneDrive
- **Why:** Ariya works from a laptop and a PC. OneDrive can sync git's files halfway through a save and corrupt the history.
- **Instead:** code in `C:\Users\ariya\dev\frontdesk` on each computer, matched through GitHub. Planning and research stay in OneDrive.

### Human grading as a development tool
- **Why:** Ariya grades AI output himself to build the test set and find failure patterns. An AI grader is trusted only after it is checked against his grades.
- **Not in the product:** gym owners never see a grading screen. The tool lives in `evals/` and runs locally.
- **What lost:** AI grading alone (no proof it grades correctly), grading inside the app (extra screens with no use to a gym)

## December 19, 2026

### API: AWS Lambda
- **Why:** free at demo traffic (1 million requests a month, with no end date), sleeps when unused, and runs the same container as local development
- **What lost:** Render free (about a minute to wake), Amazon ECS (about $58 a month for one small container and its load balancer), EC2 (a server to look after), App Runner (closed to new customers on April 30, 2026)
- **Cost of this choice:** more setup, and AI work needs a queue and a worker, because Lambda stops after it answers
- **Change it if:** waking up is too slow, or a job needs more than 15 minutes

### AWS setup: SAM template (replaced December 20 by Terraform)
- **Why:** made by AWS for Lambda, and small enough to understand fully
- **What lost:** Terraform (used in more places, but more to set up for one or two functions)

### Database: PostgreSQL, hosted on Neon
- **Why Postgres:** it can refuse double bookings by itself, and it handles AI search (pgvector) in the same database
- **Why Neon:** free for 1 GB, and wakes by itself. Supports pgvector and btree_gist.
- **Viewer:** pgAdmin, for both the local and Neon databases. phpMyAdmin works only with MySQL and MariaDB.
- **What lost:** MySQL (no built-in rule against overlapping times), Supabase (free projects pause after a quiet week and need a manual restart), Amazon RDS (bills every hour)
- **Change it if:** it runs past 100 compute hours a month

### Web app: Vercel (replaced December 20 by S3 and CloudFront)
- **Why:** made for Next.js, and the first page loads without waiting for the API
- **Change it if:** a gym starts paying. The free plan is for personal projects only.

### UI: template first, then Ariya's own design
- **Why:** getting it working matters most, and plain parts are easy to replace
- **What lost:** a full dashboard starter (extra features to remove), building from scratch now (slow)

### Repo: public
- **Why:** shows steady work, and reviewers can read it without special access
- **Cost of this choice:** no secrets or private notes can ever go in

### Sign-in: Google, in step 4
- **Why:** no passwords to store
- **What lost:** email and password (resets and security to handle), emailed links (real email arrives in step 7)
