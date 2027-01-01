# EnsureVault

An insurance app where customers buy policies, pay and make claims, and staff check and decide them. Every claim gets an automated review that reads the documents and explains what looks wrong. A person always makes the decision.

![A claims manager looking at a high-risk claim and the reasons for it](docs/images/claim-review.png)

**Built with** Next.js, React, TypeScript, Tailwind, Python, FastAPI and MySQL 8 (raw SQL, triggers, procedures and views).

EnsureVault is a demo. The people are made up, payments accept test cards only, and no real money moves.

## Try it

You need Docker. This starts everything with demo data:

```bash
docker compose up --build
```

Open <http://localhost:3000>, choose **Sign in**, and pick a demo account.

| Sign in as | To see |
| --- | --- |
| Customer | Policies, a payment to make, and claims |
| New customer | What's locked until your identity is checked |
| Agent | Identity checks, policy requests and commission |
| Claims manager | The claim queue, including one suspicious claim |
| Admin | Company figures, plans, staff accounts and the activity log |

## How it works

1. A customer signs up and uploads an identity document. Their agent verifies it.
2. They ask for a policy. The agent approves it, and cover starts with the first payment.
3. They make a claim and attach PDFs or photos.
4. A claims manager runs the review, reads the reasons, and approves or rejects.
5. An approved claim is paid out, and each step goes in the activity log.

| Customer | Agent | Admin |
| --- | --- | --- |
| ![Customer dashboard](docs/images/customer.png) | ![Agent dashboard](docs/images/agent.png) | ![Admin dashboard](docs/images/admin.png) |

### The claim review

Built-in checks score each claim from 0 to 100. They look for things like a document already used for another claim, an amount the documents don't support, a missing name, dates before the incident, and claims made soon after buying. Each point comes with its reason.

Add a Gemini API key and Gemini also reads the files, including photos. Its findings can only raise the score, never lower it, and the review still works if Gemini is down. Approving a high-risk claim requires a written reason.

### Keeping it safe

- **Access:** passwords are hashed with Argon2, logins use HttpOnly cookies, and the server checks the person's role and whose record it is on every request.
- **Money:** the database itself refuses a claim above the cover left. Policies and payments are locked while they change, and a repeated payment request is charged once.
- **History:** the database refuses changes to the activity log.

## Run it without Docker

You need MySQL 8, Python 3.12 with [uv](https://docs.astral.sh/uv/), and Node 24.

```bash
cd backend
cp .env.example .env                  # fill in your MySQL login
uv sync
uv run python -m src.db_init --seed   # creates the database and demo data
uv run uvicorn src.main:app --reload
```

```bash
cd frontend
npm ci
npm run dev
```

The API's own documentation is at <http://localhost:8000/docs>.

## Test it

```bash
cd backend && uv run pytest     # needs MySQL; uses its own test databases
cd frontend && npm test
cd frontend && npm run e2e      # needs the app running with fresh demo data
```

GitHub runs all of these on every pull request, with the last one against the Docker setup.

## Put it online

Run the Docker setup on any server behind HTTPS. Put `SECRET_KEY`, `DB_PASSWORD` and `COOKIE_SECURE=true` in a `.env` file next to `docker-compose.yml`. To host the website separately, build it with `BACKEND_URL` set to the backend's address.

The demo accounts share a public password, admin included, so treat a public copy as a showcase and keep real data out of it.

## Who made it

EnsureVault began as a six-person group project for Database Systems (CSF212) at BITS Pilani, Goa. [PROJECT_MEMBERS.md](PROJECT_MEMBERS.md) lists who did what, and [docs/course](docs/course) has the original documents. [docs/IMPROVEMENT_LOG.md](docs/IMPROVEMENT_LOG.md) records the later rewrite, with test results.
