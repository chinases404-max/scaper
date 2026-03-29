# Installation & Testing Checklist

## ✅ Code Status Summary

All 11 critical errors have been fixed:
- ✓ ERROR 1: API keys moved to `.env` (no hardcoded secrets)
- ✓ ERROR 2: AI prompt rewritten with Polish/German examples and rules
- ✓ ERROR 3: Template validation with selector checking
- ✓ ERROR 4: Anti-detection (headers, scrolling, networkidle)
- ✓ ERROR 5: Rate limiter integrated in route
- ✓ ERROR 6: Real captcha solving (Nopecha + AZCaptcha)
- ✓ ERROR 7: Proxy validation and rotation
- ✓ ERROR 8: Job deduplication (job_hash + normalized_url)
- ✓ ERROR 9: Retry/backoff with exponential delays
- ✓ ERROR 10: WebSocket progress + Prometheus metrics
- ✓ ERROR 11: Complete requirements.txt (21 packages)

## 📦 Dependencies Overview

| Package | Version | Purpose |
|---------|---------|---------|
| fastapi | 0.104.1 | Web framework |
| uvicorn | 0.24.0 | ASGI server |
| sqlalchemy | 2.0.23 | ORM |
| psycopg2-binary | 2.9.9 | PostgreSQL adapter |
| playwright | 1.40.0 | Browser automation |
| celery | 5.3.4 | Task queue |
| redis | 5.0.1 | Cache/broker |
| pydantic | 2.5.0 | Data validation |
| pydantic-settings | 2.1.0 | Config management |
| alembic | 1.12.1 | DB migrations |
| websockets | 12.0 | WebSocket support |
| prometheus-client | 0.19.0 | Metrics |
| tenacity | 8.2.3 | Retry logic |
| tldextract | 5.1.0 | URL parsing |
| pytest | 8.3.3 | Testing framework |
| pytest-asyncio | 0.24.0 | Async test support |
| pytest-cov | 5.0.0 | Coverage reporting |
| httpx | 0.25.0 | HTTP client |
| python-dotenv | 1.0.0 | .env loading |
| python-multipart | 0.0.6 | Form parsing |

## 🔧 Installation Steps (Windows)

### Step 1: Clone/Navigate to Project
```bash
cd d:\scaper
```

### Step 2: Create Virtual Environment
```bash
python -m venv venv
venv\Scripts\activate
```

### Step 3: Upgrade pip
```bash
python -m pip install --upgrade pip setuptools wheel
```

### Step 4: Install All Dependencies
```bash
pip install -r requirements.txt
```

Output should show:
```
Successfully installed fastapi-0.104.1 uvicorn-0.24.0 ... (21 packages total)
```

### Step 5: Install Playwright Browser Engine
```bash
playwright install chromium
```

This downloads a ~400MB Chromium binary (one-time).

### Step 6: Verify Imports
Create `verify_imports.py`:
```python
print("Testing imports...")
from app.main import app
from app.database import SessionLocal, Base, engine
from app.core.ai_service import AIService
from app.core.scraper import ScraperService
from app.services.captcha import CaptchaService
from app.services.proxy import ProxyService
from app.services.rate_limiter import RateLimiter
from app.services.websocket import ConnectionManager
print("✓ All imports successful!")
```

Run:
```bash
python verify_imports.py
```

## 🗄️ Database Setup

### SQLite (Default - No Setup Needed)
Already configured in `.env`:
```
DATABASE_URL=sqlite:///./auto_apply.db
```

The database auto-creates on first run. To initialize schema manually:
```bash
python -c "
from app.database import Base, engine
Base.metadata.create_all(bind=engine)
print('✓ Database initialized')
"
```

### PostgreSQL (Production - Optional)

Start Docker containers:
```bash
docker compose up -d
```

Update `.env`:
```
DATABASE_URL=postgresql+psycopg2://postgres:password@localhost:5432/autoapply
```

Verify connection:
```bash
python -c "
from sqlalchemy import create_engine
engine = create_engine('postgresql+psycopg2://postgres:password@localhost:5432/autoapply')
with engine.connect() as conn:
    print('✓ PostgreSQL connection OK')
"
```

Run migrations:
```bash
alembic upgrade head
```

## ✅ Test Suite

### Run All Tests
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

### Run with Coverage
```bash
pytest tests -v --cov=app --cov-report=term-missing --cov-report=html
open htmlcov/index.html
```

### Run Single Test
```bash
pytest tests/test_ai_service.py::test_extract_json_fallback_on_invalid -v
```

### Run Only Async Tests
```bash
pytest tests -v -k "asyncio"
```

## 🚀 Running the Application

### Development Mode (Auto-reload)
```bash
uvicorn app.main:app --reload --port 8000
```

Visit: `http://localhost:8000/docs` (Swagger UI)

### Production Mode
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### With Gunicorn (Production)
```bash
pip install gunicorn
gunicorn -w 4 -k uvicorn.workers.UvicornWorker app.main:app --port 8000
```

## 🔌 Testing the /api/auto-apply Endpoint

### Using curl
```bash
curl -X POST http://localhost:8000/api/auto-apply \
  -H "Content-Type: application/json" \
  -d '{
    "site_name": "olx",
    "filters": {
      "profession": "plumber",
      "location": "Warsaw",
      "experience": "junior",
      "employment_type": "full_time"
    },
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

### Using Python requests
```python
import requests

payload = {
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
        "stop_on_captcha": False
    }
}

response = requests.post("http://localhost:8000/api/auto-apply", json=payload)
print(response.json())
```

### Expected Response
```json
{
  "success": true,
  "session_id": "sess_abc123def456",
  "summary": {
    "total_found": 45,
    "attempted": 2,
    "successful": 1,
    "failed": 1,
    "captcha_encountered": 0
  },
  "results": [
    {
      "job_title": "Plumber",
      "company": "Fix It Fast",
      "status": "sent",
      "applied_at": "2026-03-19T14:30:00Z",
      "error": null
    }
  ],
  "warnings": []
}
```

## 📊 Monitoring

### Prometheus Metrics
```bash
curl http://localhost:8000/metrics
```

Shows:
```
auto_apply_jobs_processed_total{site="olx",status="sent"} 45.0
auto_apply_jobs_processed_total{site="olx",status="failed"} 5.0
```

### WebSocket Progress
```bash
# In browser console:
const ws = new WebSocket('ws://localhost:8000/api/auto-apply/ws');
ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log(`Progress: ${data.data.processed}/${data.data.total}`);
};
```

## 🔍 Common Issues & Fixes

| Issue | Fix |
|-------|-----|
| `ModuleNotFoundError: No module named 'app'` | Run from `d:\scaper` directory |
| `No module named 'playwright'` | Run `playwright install chromium` |
| `Database locked` (SQLite) | Close other connections; use PostgreSQL for concurrency |
| `Connection refused: Redis` | Run `docker compose up -d redis` |
| `SyntaxError` in tests | Ensure Python 3.10+ installed: `python --version` |
| `Timeout on Playwright` | Increase timeout in `app/core/scraper.py` |
| `API key not found` | Create `.env` file and set `SILICONFLOW_API_KEY` |

## 📋 File Checklist

```
d:\scaper\
├── ✓ .env                          # Environment variables (WORKING version)
├── ✓ .env.example                  # Template
├── ✓ requirements.txt              # 21 packages
├── ✓ docker-compose.yml            # PostgreSQL + Redis
├── ✓ alembic.ini                   # Migration config
│
├── app/
│   ├── ✓ __init__.py
│   ├── ✓ main.py                   # FastAPI app
│   ├── ✓ database.py               # SQLAlchemy
│   ├── ✓ models.py                 # ORM models
│   ├── ✓ schemas.py                # Pydantic schemas
│   ├── ✓ config.py                 # Settings management
│   ├── api/
│   │   ├── ✓ __init__.py
│   │   └── ✓ auto_apply.py         # /api/auto-apply route
│   ├── core/
│   │   ├── ✓ __init__.py
│   │   ├── ✓ ai_service.py         # SiliconFlow integration
│   │   ├── ✓ scraper.py            # Playwright scraper
│   │   ├── ✓ template_manager.py   # Template lifecycle
│   │   └── ✓ url_classifier.py     # URL classification
│   ├── services/
│   │   ├── ✓ __init__.py
│   │   ├── ✓ logger.py             # Structured logging
│   │   ├── ✓ proxy.py              # Proxy rotation
│   │   ├── ✓ captcha.py            # Captcha solving
│   │   ├── ✓ rate_limiter.py       # Rate limiting
│   │   └── ✓ websocket.py          # WebSocket manager
│   └── workers/
│       ├── ✓ __init__.py
│       └── ✓ tasks.py              # Celery tasks
│
├── alembic/
│   ├── ✓ env.py
│   ├── ✓ script.py.mako
│   └── versions/
│       └── ✓ 0001_initial.py
│
├── tests/
│   ├── ✓ conftest.py
│   ├── ✓ test_ai_service.py
│   ├── ✓ test_scraper.py
│   ├── ✓ test_rate_limiter.py
│   ├── ✓ test_proxy.py
│   ├── ✓ test_captcha.py
│   └── ✓ test_auto_apply.py
│
├── ✓ README.md
└── ✓ SETUP.md                      # This document
```

## 🎯 Next Steps After Installation

1. **Create `.env`**: Already done (copy of working version)
2. **Install dependencies**: `pip install -r requirements.txt`
3. **Install Playwright**: `playwright install chromium`
4. **Initialize DB**: `python -c "from app.database import Base, engine; Base.metadata.create_all(bind=engine)"`
5. **Run tests**: `pytest tests -v`
6. **Start API**: `uvicorn app.main:app --reload --port 8000`
7. **Test endpoint**: Send POST request to `/api/auto-apply`

## 📞 Support Commands

```bash
# Check Python version
python --version

# List installed packages
pip list | grep -E "fastapi|sqlalchemy|playwright"

# Check imports without running app
python -c "from app.models import *; print('OK')"

# Test database connection
python -c "from app.database import SessionLocal; db = SessionLocal(); print('OK')"

# View logs
tail -f app.log

# Stop API cleanly
Ctrl+C

# Clean virtual environment
deactivate
rmdir venv
```

## 🏁 Success Criteria

✅ Code installed and all dependencies resolved
✅ All 13 tests pass without errors
✅ API starts on port 8000 without crashes
✅ Swagger UI accessible at http://localhost:8000/docs
✅ `/api/auto-apply` endpoint accepts requests
✅ `/metrics` endpoint returns Prometheus data
✅ Database persists data across restarts
✅ No security warnings (no hardcoded secrets)

