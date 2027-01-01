# EnsureVault backend

FastAPI and MySQL 8, using raw SQL. Setup is in the [main README](../README.md).

- `sql/`: tables, procedures, triggers and views, run in number order by `python -m src.db_init`
- `sql/optional/`: example read-only and staff database roles
- `src/routers/`: the API, one file per area
- `src/services/`: pricing, the test payment gateway, file checks, claim review, Gemini and the activity log
- `src/demo_data.py`: the demo people, policies and claims
- `tests/`: run with `uv run pytest`

`db_init` takes `--seed` (add demo data), `--if-empty` (leave an existing database alone) and `--reset` (**erases** the database first).

Settings are explained in `.env.example`.

## Original module owners

| Module | Owner |
|--------|-------|
| Policy Management | Aayush Kushwaha |
| Risk Assessment | Aayush Kushwaha |
| Premium Calculation | Aayush Kushwaha |
| Claims Submission | Aaditya Lahori |
| Payouts & Finance | Aaditya Lahori |
| DB Connection & Architecture | Dhruv Shah |
| Triggers & Data Integrity | Pranav Lorekar |
