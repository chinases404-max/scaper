# AI Auto-Apply Backend

## Setup
1. Create venv: `python -m venv venv`
2. Activate:
   - Windows: `venv\\Scripts\\activate`
   - Linux/macOS: `source venv/bin/activate`
3. Install deps: `pip install -r requirements.txt`
4. Install browser: `playwright install chromium`

## Configuration
1. Copy `.env.example` to `.env`
2. Set keys:
   - `SILICONFLOW_API_KEY`
   - `NOPECHA_API_KEY`
   - `AZCAPTCHA_API_KEY`
3. Set DB/Redis URLs if needed.

## Run dependencies
`docker compose up -d`

## Migrations
`alembic upgrade head`

## Run services
- API: `uvicorn app.main:app --reload --port 8000`
- Worker: `celery -A app.workers.tasks worker --loglevel=info`
- Beat: `celery -A app.workers.tasks beat --loglevel=info`                    

## API
- `POST /api/auto-apply`
- WebSocket progress: `GET ws://localhost:8000/api/auto-apply/ws`
- Metrics: `GET /metrics`

## Testing
`pytest tests -v --cov=app --cov-report=term-missing`

## Troubleshooting
- If Playwright fails, run `playwright install chromium`.
- If DB connection fails, verify `DATABASE_URL`.
- If captcha fails, verify provider keys and account balance.
- In this environment, test execution via tool runner may fail if `pwsh` is unavailable; run commands directly in your terminal.

