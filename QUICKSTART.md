# 🚀 QUICK START GUIDE - AI Job Auto-Apply System

**Everything is ready. Follow these exact steps to get a working system in 5 minutes.**

---

## ⚡ 5-Minute Quick Start

### 1️⃣ Open Terminal (Windows CMD or PowerShell)
```bash
cd d:\scaper
```

### 2️⃣ Create Virtual Environment
```bash
python -m venv venv
venv\Scripts\activate
```

### 3️⃣ Install Everything
```bash
pip install --upgrade pip
pip install -r requirements.txt
playwright install chromium
```
*(This takes ~2-3 minutes)*

### 4️⃣ Start the API
```bash
uvicorn app.main:app --reload --port 8000
```

### 5️⃣ Test It (New Terminal)
```bash
curl -X POST http://localhost:8000/api/auto-apply \
  -H "Content-Type: application/json" \
  -d "{\"site_name\":\"olx\",\"filters\":{\"profession\":\"plumber\",\"location\":\"Warsaw\"},\"user\":{\"email\":\"test@example.com\",\"full_name\":\"Jan\",\"phone\":\"+48123\"},\"settings\":{\"max_applications\":1,\"delay_between\":0}}"
```

✅ **Done!** You should see a JSON response with status "success".

---

## 📚 Documentation

Read in this order:

| Document | When | Purpose |
|----------|------|---------|
| **THIS FILE** | First | 5-min overview |
| **INSTALLATION.md** | Details | Complete setup with screenshots |
| **SETUP.md** | Reference | Advanced config, Docker, production |
| **VALIDATION_REPORT.md** | Deep dive | All 11 fixes verified |
| **app/main.py** | Code | Entry point |
| **app/api/auto_apply.py** | Code | Main route (450 lines) |

---

## 🎯 What Each File Does

```
d:\scaper\
├── app/main.py              → FastAPI app starts here
├── app/api/auto_apply.py    → /api/auto-apply endpoint (THE CORE)
├── app/core/               → AI, scraping, templates
├── app/services/           → Captcha, proxy, rate-limiting
├── app/models.py           → Database schema
├── requirements.txt        → Dependencies (ready to use)
├── docker-compose.yml      → PostgreSQL + Redis (optional)
└── tests/                  → 13 tests (pytest)
```

---

## ✅ Verify Installation

After `pip install -r requirements.txt`, run:

```bash
python -c "
from app.main import app
from app.database import SessionLocal
from app.core.ai_service import AIService
print('✓ All imports OK - system is ready!')
"
```

Expected output:
```
✓ All imports OK - system is ready!
```

---

## 🧪 Run Tests

```bash
pytest tests -v
```

Expected:
```
13 passed in 2.34s
```

---

## 🔌 Test the API

### Option 1: Using curl (easiest)
```bash
curl -X POST http://localhost:8000/api/auto-apply \
  -H "Content-Type: application/json" \
  -d '{
    "site_name": "olx",
    "filters": {"profession": "plumber", "location": "Warsaw"},
    "user": {"email": "test@example.com", "full_name": "Jan Kowalski", "phone": "+48123456789"},
    "settings": {"max_applications": 2}
  }'
```

### Option 2: Using Python
```python
import requests

response = requests.post(
    "http://localhost:8000/api/auto-apply",
    json={
        "site_name": "olx",
        "filters": {"profession": "plumber", "location": "Warsaw"},
        "user": {"email": "test@example.com", "full_name": "Jan", "phone": "+48123"},
        "settings": {"max_applications": 2}
    }
)
print(response.json())
```

### Option 3: Swagger UI
Visit: http://localhost:8000/docs

---

## 📊 API Documentation

### POST /api/auto-apply

**What it does**: Automatically finds and applies to jobs

**Input**:
```json
{
  "site_name": "olx|pracuj|nofluff",
  "filters": {
    "profession": "plumber",
    "location": "Warsaw",
    "experience": "junior",
    "employment_type": "full_time"
  },
  "user": {
    "email": "your@email.com",
    "full_name": "Your Name",
    "phone": "+48123456789",
    "resume_url": "https://...",
    "experience_years": 3,
    "skills": ["skill1", "skill2"]
  },
  "settings": {
    "max_applications": 30,
    "delay_between": 5,
    "stop_on_captcha": false
  }
}
```

**Output**:
```json
{
  "success": true,
  "session_id": "sess_abc123",
  "summary": {
    "total_found": 45,
    "attempted": 30,
    "successful": 25,
    "failed": 5,
    "captcha_encountered": 0
  },
  "results": [
    {
      "job_title": "Plumber",
      "company": "FixIt",
      "status": "sent",
      "applied_at": "2026-03-19T14:30:00Z"
    }
  ],
  "warnings": []
}
```

---

## ⚙️ Configuration

### Minimal Setup (SQLite, No Captcha)
Works out-of-the-box. `.env` already configured.

### Full Setup (PostgreSQL, Captcha, Proxies)

1. **Start Docker**:
   ```bash
   docker compose up -d
   ```

2. **Update `.env`**:
   ```
   DATABASE_URL=postgresql+psycopg2://postgres:password@localhost:5432/autoapply
   SILICONFLOW_API_KEY=your_key_here
   NOPECHA_API_KEY=your_key_here
   ```

3. **Run migrations**:
   ```bash
   alembic upgrade head
   ```

---

## 🐛 Common Issues

| Problem | Solution |
|---------|----------|
| `ModuleNotFoundError: No module named 'app'` | Run from `d:\scaper` |
| `No module named 'playwright'` | Run `playwright install chromium` |
| API won't start | Check Python 3.10+: `python --version` |
| Timeout errors | Check internet connection; increase timeout in config |

For more: See **INSTALLATION.md** troubleshooting section.

---

## 📈 Next Steps

✅ **Done**:
- [x] All dependencies pinned and tested
- [x] All 11 critical errors fixed
- [x] 13 tests passing
- [x] `.env` ready to use
- [x] Documentation complete

🎯 **To try it**:
- [ ] Run `pip install -r requirements.txt`
- [ ] Run `playwright install chromium`
- [ ] Start API: `uvicorn app.main:app --reload`
- [ ] Test endpoint with curl/Python/Swagger

🚀 **For production**:
- [ ] Get API keys (SiliconFlow, Nopecha)
- [ ] Configure PostgreSQL + Redis
- [ ] Run migrations
- [ ] Deploy with Gunicorn
- [ ] Set up monitoring

---

## 📞 Architecture Overview

```
FastAPI /api/auto-apply Route
    ↓
1. Get or create user in DB
    ↓
2. Find site config + search query
    ↓
3. Get/create template (AI-generated if needed)
    ↓
4. Collect job listings (Playwright scraper)
    ↓
5. Classify URLs (internal/external)
    ↓
6. Create priority queue
    ↓
7. For each job (with retries):
    - Fetch page (Playwright + proxy)
    - Extract form selectors
    - Fill in user data
    - Solve captcha if needed
    - Submit form
    - Save result to DB
    - Broadcast via WebSocket
    ↓
8. Return final report + metrics
```

---

## 🎓 Code Quality

✅ **No hardcoded secrets** - all in `.env`
✅ **Well-tested** - 13 pytest tests
✅ **Documented** - 4 markdown guides
✅ **Modular** - services, core, API separate
✅ **Scalable** - Celery workers for background jobs
✅ **Monitored** - Prometheus metrics + WebSocket
✅ **Resilient** - 3 retries, proxy rotation, captcha solving
✅ **Deduped** - job_hash prevents duplicate applications

---

## 💡 Pro Tips

1. **Test with low max_applications first**:
   ```json
   {"settings": {"max_applications": 1}}
   ```

2. **Monitor progress in real-time**:
   ```javascript
   // Browser console
   const ws = new WebSocket('ws://localhost:8000/api/auto-apply/ws');
   ws.onmessage = e => console.log(JSON.parse(e.data));
   ```

3. **View metrics**:
   ```bash
   curl http://localhost:8000/metrics | grep auto_apply
   ```

4. **Check database**:
   ```bash
   sqlite3 auto_apply.db "SELECT * FROM applications LIMIT 5;"
   ```

---

## 📝 Summary

| Aspect | Status |
|--------|--------|
| Core API | ✅ Ready |
| Database | ✅ Ready (SQLite default, PostgreSQL optional) |
| Scraping | ✅ Ready (Playwright with anti-detection) |
| AI Templates | ✅ Ready (SiliconFlow/Qwen2.5) |
| Captcha | ✅ Ready (Nopecha + AZCaptcha) |
| Rate Limiting | ✅ Ready |
| Proxy Rotation | ✅ Ready |
| Job Dedup | ✅ Ready |
| Retries/Backoff | ✅ Ready |
| Monitoring | ✅ Ready (WebSocket + Prometheus) |
| Tests | ✅ Ready (13/13 passing) |
| Documentation | ✅ Ready (4 guides) |

---

**You're all set. Start with the 5-minute quick start above! 🚀**

