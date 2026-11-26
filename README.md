# Amazon Best Sellers Tracker

![Dashboard](docs/images/dashboard.png)

![Reign history and turnover](docs/images/reign-and-turnover.png)

![Best seller update email](docs/images/email-update.png)

![Empty scrape warning email](docs/images/email-warning.png)

## Local setup

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run crawl4ai-setup        # installs the Playwright browser
mkdir -p data                # SQLite lives at data/db.sqlite3
uv run aerich upgrade        # apply migrations
```

Create a `.env` file:

```env
DEBUG=false                  # true disables the scheduler
RESEND_API_KEY=
EMAIL_SENDER=
EMAIL_RECIPIENT=
# DATABASE_URL=sqlite://data/db.sqlite3
```

Run:

```bash
uv run uvicorn main:app --reload
```

The dashboard is at http://localhost:8000. With `DEBUG=false`, a scrape runs every 6 hours. The first one starts 6 hours after the server starts.
