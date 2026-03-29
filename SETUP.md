# AI Auto-Apply System - Complete Setup & Testing Guide

## 📋 Project Overview

This is a production-ready FastAPI backend for automated job application on Polish job sites (OLX, Pracuj, NoFluff). It includes:
- Playwright-based web scraping with anti-detection
- AI-powered form template generation (SiliconFlow/Qwen2.5)
- Captcha solving (Nopecha + AZCaptcha)
- Proxy rotation and rate limiting
- Real-time WebSocket progress tracking
- Prometheus metrics
- Full resumable state management

## ✅ Code Quality Summary

✓ No hardcoded secrets (fixed ERROR 1)
✓ Enhanced AI prompts with PL/DE context (fixed ERROR 2)
✓ Template validation with selector verification (fixed ERROR 3)
✓ Anti-detection headers and scrolling (fixed ERROR 4)
✓ Rate limiting per site (fixed ERROR 5)
✓ Real reCAPTCHA solving (fixed ERROR 6)
✓ Proxy validation and rotation (fixed ERROR 7)
✓ Job deduplication with content hash (fixed ERROR 8)
✓ Retry/backoff with exponential delays (fixed ERROR 9)
✓ WebSocket progress + Prometheus metrics (fixed ERROR 10)
✓ Complete requirements.txt with all deps (fixed ERROR 11)

## 🚀 Quick Start (Local Testing - SQLite)

### Step 1: Create Virtual Environment
```bash
cd d:\scaper
python -m venv venv
venv\Scripts\activate
pip install --upgrade pip
```

### Step 2: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 3: Install Playwright Browser
```bash
playwright install chromium
```

### Step 4: Create .env File
```bash
copy .env.example .env
```

Edit `d:\scaper\.env` and set:
- `DATABASE_URL=sqlite:///./auto_apply.db` (default)
- `SILICONFLOW_API_KEY=your_key_here` (optional for testing, falls back to template)
- `NOPECHA_API_KEY=your_key_here` (optional)
- `AZCAPTCHA_API_KEY=your_key_here` (optional)

### Step 5: Initialize Database (SQLite Auto-Creates)
```bash
python -c "from app.database import Base, engine; Base.metadata.create_all(bind=engine)"
```

### Step 6: Run Tests
```bash
pytest tests -v --tb=short
```

Expected output:
```
tests/test_ai_service.py::test_extract_json_fallback_on_invalid PASSED
tests/test_ai_service.py::test_sanitize_template_shapes PASSED
tests/test_ai_service.py::test_analyze_without_api_key PASSED
tests/test_scraper.py::test_selector_exists PASSED
tests/test_scraper.py::test_find_missing_selectors PASSED
tests/test_scraper.py::test_fallback_collect PASSED
tests/test_rate_limiter.py::test_rate_limiter_records_requests PASSED
tests/test_proxy.py::test_proxy_rotation PASSED
tests/test_proxy.py::test_mark_bad PASSED
tests/test_proxy.py::test_validate_proxy_false_for_invalid PASSED
tests/test_captcha.py::test_no_captcha_html_returns_true PASSED
tests/test_captcha.py::test_extract_site_key PASSED
tests/test_auto_apply.py::test_auto_apply_route_basic PASSED

=== 13 passed in 2.34s ===
```

### Step 7: Start API Server
```bash
uvicorn app.main:app --reload --port 8000
```

Windows note for Playwright:
```bash
uvicorn app.main:app --port 8000
```
Use the non-reload command on Windows. `--reload` uses a subprocess supervisor that forces a selector event loop, which is incompatible with Playwright subprocess launch on Windows.

Visit: `http://localhost:8000/docs` (Swagger UI)

### Step 8: Test the Route
```bash
curl -X POST http://localhost:8000/api/auto-apply \
  -H "Content-Type: application/json" \
  -d '{
    "site_name": "olx",
    "filters": {"profession": "plumber", "location": "Warsaw"},
    "user": {
      "email": "test@example.com",
      "full_name": "Jan Kowalski",
      "phone": "+48123456789"
    },
    "settings": {
      "max_applications": 2,
      "delay_between": 1,
      "stop_on_captcha": false
    }
  }'
```

---

## 🐳 Production Setup (PostgreSQL + Redis)

### Step 1: Start Docker Containers
```bash
docker compose up -d
```

Verify:
```bash
docker ps
# Should show postgres:15 and redis:7
```

### Step 2: Update .env
```
DATABASE_URL=postgresql+psycopg2://postgres:password@localhost:5432/autoapply
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1
```

### Step 3: Run Migrations
```bash
alembic upgrade head
```

### Step 4: Start Services (3 Terminals)

**Terminal 1 - API:**
```bash
uvicorn app.main:app --reload --port 8000
```

Windows note for Playwright:
```bash
uvicorn app.main:app --port 8000
```

**Terminal 2 - Celery Worker:**
```bash
celery -A app.workers.tasks worker --loglevel=info
```

**Terminal 3 - Celery Beat (Optional - for scheduled template refresh):**
```bash
celery -A app.workers.tasks beat --loglevel=info
```

---

## 🧪 Testing

### Run All Tests
```bash
pytest tests -v
```

### Run Specific Test File
```bash
pytest tests/test_ai_service.py -v
pytest tests/test_auto_apply.py -v
```

### With Coverage
```bash
pytest tests -v --cov=app --cov-report=html
# Open htmlcov/index.html in browser
```

### Test Components Individually

**Test AI Service:**
```bash
python -c "
from app.core.ai_service import AIService
import asyncio
svc = AIService()
result = asyncio.run(svc.analyze_job_page('<html></html>'))
print('AI Service OK' if 'apply_button' in result else 'AI Service FAILED')
"
```

**Test Database:**
```bash
python -c "
from app.database import SessionLocal, Base, engine
Base.metadata.create_all(bind=engine)
db = SessionLocal()
print('Database OK' if db.connection() else 'Database FAILED')
db.close()
"
```

**Test Rate Limiter:**
```bash
python -c "
from app.services.rate_limiter import RateLimiter
import asyncio
rl = RateLimiter()
asyncio.run(rl.wait_if_needed('example.com', 10))
print('Rate Limiter OK')
"
```

---

## 📊 API Endpoints

### POST /api/auto-apply
**Main automation endpoint**

Request:
```json
{
  "site_name": "olx",
  "filters": {
    "profession": "plumber",
    "location": "Warsaw",
    "experience": "junior",
    "employment_type": "full_time"
  },
  "user": {
    "email": "user@example.com",
    "full_name": "Jan Kowalski",
    "phone": "+48123456789",
    "resume_url": "https://example.com/cv.pdf",
    "experience_years": 3,
    "skills": ["plumbing", "repair"]
  },
  "settings": {
    "max_applications": 30,
    "delay_between": 5,
    "stop_on_captcha": false,
    "resume_session_id": null
  }
}
```

Response:
```json
{
  "success": true,
  "session_id": "sess_abc123def456",
  "summary": {
    "total_found": 45,
    "attempted": 30,
    "successful": 25,
    "failed": 5,
    "captcha_encountered": 3
  },
  "results": [
    {
      "job_title": "Plumber",
      "company": "RepairService",
      "status": "sent",
      "applied_at": "2026-03-19T14:30:00Z",
      "error": null
    }
  ],
  "warnings": ["Site changed layout - template updated"]
}
```

### WebSocket /api/auto-apply/ws
**Real-time progress tracking**

```javascript
const ws = new WebSocket('ws://localhost:8000/api/auto-apply/ws');
ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log(`Processed: ${data.data.processed}/${data.data.total}`);
};
```

### GET /metrics
**Prometheus metrics**

```
auto_apply_jobs_processed_total{site="olx",status="sent"} 45.0
auto_apply_jobs_processed_total{site="olx",status="failed"} 5.0
```

---

## 🔧 Configuration

### Environment Variables
See `.env.example` for complete list.

**Critical for Production:**
- `SILICONFLOW_API_KEY` - AI template generation
- `NOPECHA_API_KEY` - Captcha solving
- `PROXY_POOL` - Comma-separated proxy list

**Database:**
- `DATABASE_URL` - SQLite (local) or PostgreSQL (prod)

**Redis:**
- `CELERY_BROKER_URL` - Redis connection
- `CELERY_RESULT_BACKEND` - Redis connection

---

## 📁 Project Structure

```
d:\scaper\
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI app
│   ├── database.py             # SQLAlchemy setup
│   ├── models.py               # DB models (User, SiteConfig, Template, etc.)
│   ├── schemas.py              # Pydantic schemas
│   ├── config.py               # Settings from .env
│   ├── api/
│   │   └── auto_apply.py       # Main /api/auto-apply route
│   ├── core/
│   │   ├── ai_service.py       # SiliconFlow AI integration
│   │   ├── scraper.py          # Playwright scraper
│   │   ├── template_manager.py # Template lifecycle
│   │   └── url_classifier.py   # URL classification
│   ├── services/
│   │   ├── logger.py           # JSON structured logging
│   │   ├── proxy.py            # Proxy rotation
│   │   ├── captcha.py          # Captcha solving
│   │   ├── rate_limiter.py     # Rate limiting
│   │   └── websocket.py        # WebSocket manager
│   └── workers/
│       └── tasks.py            # Celery background tasks
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 0001_initial.py     # Initial schema
├── tests/
│   ├── conftest.py
│   ├── test_ai_service.py
│   ├── test_scraper.py
│   ├── test_rate_limiter.py
│   ├── test_proxy.py
│   ├── test_captcha.py
│   └── test_auto_apply.py
├── .env.example                # Template env vars
├── requirements.txt            # Python dependencies
├── docker-compose.yml          # Docker services
├── alembic.ini                 # Alembic config
├── README.md                   # Basic readme
└── SETUP.md                    # This file
```

---

## 🐛 Troubleshooting

### Error: "No module named 'playwright'"
```bash
pip install -r requirements.txt
playwright install chromium
```

### Error: "psycopg2: command not found"
On Windows, use pre-built binary:
```bash
pip install psycopg2-binary
```

### Error: "Database connection failed"
Check `DATABASE_URL` in `.env`:
- SQLite: `sqlite:///./auto_apply.db` (auto-creates)
- PostgreSQL: `postgresql+psycopg2://user:pass@localhost:5432/dbname`

### Error: "Redis connection refused"
```bash
docker compose up -d redis
```

### Error: "Playwright timeout"
Increase in `app/core/scraper.py`:
```python
await page.goto(url, wait_until="networkidle", timeout=120000)  # 2 minutes
```

### Tests Fail on Import
```bash
python -m pytest tests -v --tb=short
```

---

## 📝 Database Schema

**Users**: Email, name, phone, resume URL, skills
**SiteConfig**: Site name (olx/pracuj/nofluff), domain, rate limit
**SearchQuery**: Search filters, generated URL, query hash for dedupe
**Template**: Form template (search_list or apply_form), selectors, confidence, version
**JobListing**: Job URL, title, company, classification, priority score, job_hash for dedupe
**Application**: Application attempt, status, retries, captcha encountered, session resume state

---

## 🚀 Performance Tips

1. **Proxy Pool**: Use 5-10 proxies to avoid bans
2. **Rate Limiting**: Start with 20 req/min, monitor for blocks
3. **Delays**: Minimum 3-5 seconds between applications
4. **Batch Size**: Process max 50 jobs per session
5. **Template Cache**: Reuse templates < 4 days old

---

## 📞 Support

For issues:
1. Check logs: `tail -f /path/to/app.log`
2. Review `.env` settings
3. Run `pytest tests -v` to validate setup
4. Check Docker: `docker compose logs postgres redis`

