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

## Deploy to Cloudflare

Already set up: the D1 database `student-track` (region APAC, id in `wrangler.jsonc`) and its tables.
Every push to `main` runs the tests, applies new files in `migrations/`, and deploys.

GitHub needs two repository secrets (*Settings > Secrets and variables > Actions*):

- `CLOUDFLARE_API_TOKEN`: a Cloudflare API token with *Workers Scripts: Edit*, *D1: Edit*, *Account Settings: Read*
- `CLOUDFLARE_ACCOUNT_ID`: the Cloudflare account ID

The site is at `https://student-track.m9015003.workers.dev`.

First teacher account: in Cloudflare, *Workers & Pages > student-track > Settings > Variables and Secrets*,
add a **Secret** named `SETUP_CODE`, then open the site and enter that code on the setup page.
After the first teacher exists, the setup page no longer works.

## Notes

- Time zone for "late" homework is set by `UTC_OFFSET_HOURS` in `wrangler.jsonc` (default 8, Taiwan).
- To change or add UI text, edit `public/i18n.js`. Every key must exist in both `en` and `zh`.
