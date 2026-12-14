# student-track

A web app for tracking student attendance and homework, in English and Traditional Chinese.
The frontend, the FastAPI backend and the D1 database all run on Cloudflare Workers (Python).

- Teachers create classes, add students, take attendance (present / late / absent / leave),
  create assignments and set homework status (submitted / late / missing).
- Students log in to see their own attendance and homework, and can mark their own homework
  as submitted (it counts as late after the due date). The teacher can still change it.
- Design diagrams: [docs/uml.md](docs/uml.md)

## Project layout

| Path | What it is |
|---|---|
| `public/` | Frontend: `index.html`, `app.js`, `style.css`, `i18n.js` (all UI text, both languages) |
| `src/worker.py` | FastAPI backend, all `/api/*` routes |
| `src/db.py` | Database access (D1 on Cloudflare, SQLite locally) |
| `src/security.py` | Password hashing and session tokens |
| `migrations/` | Database tables (SQL) |
| `tests/` | API tests |
| `scripts/local_server.py` | Run the whole app locally without Cloudflare |
| `.github/workflows/deploy.yml` | Runs the tests, then deploys to Cloudflare on every push to `main` |

## Run locally

Needs [uv](https://docs.astral.sh/uv/).

```bash
uv run --no-project --with "fastapi<0.142" --with uvicorn python scripts/local_server.py
```

Open http://localhost:8000 and use the setup code `local-setup` to create the first teacher.

Run the tests:

```bash
uv run --no-project --with "fastapi<0.142" --with httpx --with pytest python -m pytest -q -o pythonpath=src tests
```

## Deploy to Cloudflare (one-time setup)

1. **Create the database.** In the Cloudflare dashboard, open *Storage & Databases > D1*,
   create a database named `student-track`, and copy its **Database ID**.
2. **Create an API token.** In *My Profile > API Tokens*, create a token with these permissions:
   *Workers Scripts: Edit*, *D1: Edit*, *Account Settings: Read*. Copy the token.
3. **Find your Account ID** on the right side of the Cloudflare dashboard home page.
4. **Add GitHub secrets.** In this repo: *Settings > Secrets and variables > Actions > New repository secret*.
   Add `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` and `D1_DATABASE_ID`.
5. **Push to `main`.** GitHub Actions runs the tests, creates the tables, and deploys.
   The site will be at `https://student-track.<your-subdomain>.workers.dev`.
6. **Set the setup code.** In Cloudflare: *Workers & Pages > student-track > Settings >
   Variables and Secrets*, add a **Secret** named `SETUP_CODE` with a value only you know.
   Open the site and use it to create the first teacher account. After that the setup page is gone.

## Notes

- Time zone for "late" homework is set by `UTC_OFFSET_HOURS` in `wrangler.jsonc` (default 8, Taiwan).
- To change or add UI text, edit `public/i18n.js`. Every key must exist in both `en` and `zh`.
