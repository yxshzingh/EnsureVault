# Improvement log

What changed in EnsureVault on 1 January 2027, why, and how each change was tested. All tests ran against a real MySQL 8 database.

## Before the changes

| Check | Result |
| --- | --- |
| Server tests | 1 test, passed. Python lint: 7 errors |
| Website tests | 7 passed. Lint: 1 error, 12 warnings |
| Known package vulnerabilities (website) | 33, including 2 critical and 17 high |
| `docker compose config` | Failed on a fresh copy, because `backend/.env` was missing |
| Sign in with a wrong password | Worked |
| Claim ₹9,00,000 on a ₹5,00,000 policy | Accepted and approved |
| Policies past their end date | 6 still marked active |
| One agent's commission | Showed ₹3,421.25, should have been ₹488.75 |
| New customer uploads an identity document | Failed, because the server had no such feature |

## Changes

### 1. Real logins and permissions

- Passwords are checked and stored as Argon2 hashes. Any password used to work.
- Logins are kept in a cookie that page scripts can't read, and end after 8 hours or when the password changes.
- The server checks role and ownership on every request. Before, only the website did, and agents could open the admin dashboard.
- Repeated wrong passwords are slowed down.
- Staff get a temporary password and must change it. Claims managers created by an admin couldn't sign in at all before.
- Database error text no longer reaches the browser.

**Tested:** `test_auth.py`, 30 passed.

### 2. Identity checks and buying a policy

- Customers can upload an identity document, and their agent verifies or rejects it. New customers used to be stuck here.
- New customers go to the agent with the fewest customers.
- Customers choose a plan and a term of 1 to 5 years. The server sets the price. Before, the customer could send their own.
- Cover starts when the first premium is paid, and policies expire on their end date.
- Beneficiary shares are limited to 100% for each policy. They used to be added up across all policies.

**Tested:** `test_identity_and_policies.py`, 9 passed.

### 3. Payments

- Payments go through a test gateway that takes test cards only and can decline them. The false "PCI-DSS compliant" claim is gone.
- Sending the same payment twice charges once.
- Agents earn commission when a premium is paid, and the leaderboard no longer counts it several times.
- The payment history request crashed before, and now works.

**Tested:** `test_payments.py`, 5 passed. On the first run 1 of the 5 failed because the test set up its dates wrongly. I fixed the test.

### 4. Claims

- Claims need real files (PDF, PNG or JPEG, up to 5 of 5 MB), checked by content. They used to take a link.
- The database refuses a claim above the cover left, outside the policy dates, or on an unpaid policy.
- One claim per policy in 24 hours, unless the earlier one was rejected.
- A rejection needs a reason, which the customer sees.

**Tested:** `test_claims.py`, 11 passed.

### 5. New: automated claim review

- Each claim gets a score from 0 to 100 with a reason for every point, such as a reused document, a missing name or an amount the bills don't support.
- With a Gemini key, Gemini also reads the files. It can only raise the score, and the review works without it.
- A person always decides. Approving a high-risk claim needs a written note.
- The help assistant moved off a retired Gemini model and a discontinued library, and now needs a login. Without a key it uses built-in answers.

**Tested:** `test_claim_review.py`, 26 passed. Gemini was tested with stand-in replies only.

### 6. New: activity log

- Logins, payments, approvals and decisions are recorded, and the database refuses edits and deletions.

**Tested:** in the server tests and the claims manager browser test.

### 7. Website

- All screens rewritten for the new server, with one-click demo accounts.
- Fixed the policy page, which crashed, and the claims region filter, which matched nothing.
- Removed charts that showed invented numbers, and messages about notifications that were never sent.

**Tested:** 20 component tests and 4 browser tests pass. Testing in a browser found three more problems, now fixed:

- Claims with more than 10 MB of files failed after 30 seconds. The browser test now sends the largest claim allowed.
- The chat button covered the remove button on the beneficiaries page. Help is now in the header.
- One help answer named a button that doesn't exist.

One component test failed at first because of a mistake in the test itself, which I corrected.

### 8. Setup, packages and documents

- `docker compose up --build` is meant to start everything from a fresh copy, with demo data and a non-root database user.
- Packages updated. Jest was replaced by Vitest, because its packages had warnings with no fix.
- GitHub now runs the server tests, website tests and browser tests on every pull request.
- The README is shorter and only claims what the app does. Seven old status documents were replaced by it, and the course documents moved to `docs/course`.

**Tested:** the Docker settings file is valid. Docker couldn't run where the work was done, so GitHub tests the build. Its first run failed because my health check asked for a page that doesn't exist, so the website never started. I corrected the address, and the second run passed.

## Choices made

- Kept the name EnsureVault.
- Premiums can be paid up to 30 days early.
- Uploaded files are stored in the database, to keep setup simple.
- Dropped three little-used features: the premium factors request, agents creating policies directly, and PDF download. Policies can be printed instead.

## Final full test

| Check | Result |
| --- | --- |
| Server tests | 81 passed |
| Website tests | 20 passed |
| Browser tests, on the production build | 4 passed |
| Python lint and formatting, website lint, type check | Clean |
| Known package vulnerabilities, server and website | 0 |
| Production build, Docker settings file | Passed |
| GitHub's checks, including the 4 browser tests against the Docker build | Passed |

The browser tests cover a wrong password, a new customer's whole journey from sign-up to claim, a manager deciding a clean and a suspicious claim, and every main page at phone width.

## Known limits

- Gemini hasn't been tried with a real key.
- Databases made by the old version must be recreated. There is no upgrade script.
- Login and help limits are kept in memory, so they reset on restart and aren't shared between servers.
- Payments are a simulation.
- The public site at ensurevault-demo.netlify.app has the website only. It looks for the server on the visitor's own computer, so sign-in can't work there until the server is hosted and `BACKEND_URL` is set.
