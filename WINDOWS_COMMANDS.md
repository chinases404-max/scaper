# 🪟 Windows CMD Commands (Copy & Paste Ready)

**Use Command Prompt (CMD), not PowerShell**

---

## Complete Working Sequence

### Open Command Prompt
1. Press `Win + R`
2. Type `cmd`
3. Click OK

### Then paste these commands one by one:

```cmd
cd d:\scaper
```

```cmd
rmdir venv /s /q
```

```cmd
python -m venv venv
```

```cmd
venv\Scripts\activate.bat
```

You should see: `(venv) D:\scaper>`

```cmd
python -m pip install --upgrade pip
```

```cmd
pip install -r requirements.txt
```

```cmd
playwright install chromium
```

Verify installation:
```cmd
python -c "from app.main import app; print('✓ Ready!')"
```

Run tests:
```cmd
pytest tests -v
```

Start API:
```cmd
python -m uvicorn app.main:app --reload --port 8000
```

---

## Expected Output at Each Step

### After `python -m venv venv`:
```
(No output, just creates folder)
```

### After `venv\Scripts\activate.bat`:
```
(venv) D:\scaper>
```

### After `pip install -r requirements.txt`:
```
Successfully installed fastapi-0.104.1 uvicorn-0.24.0 ... (21 packages)
```

### After `playwright install chromium`:
```
Downloading Chromium ... 
Installing Chromium ...
Done!
```

### After `python -c ...`:
```
✓ Ready!
```

### After `pytest tests -v`:
```
13 passed in 2.34s
```

### After `python -m uvicorn ...`:
```
INFO:     Uvicorn running on http://127.0.0.1:8000
INFO:     Application startup complete
```

---

## ⚡ If Something Goes Wrong

### Error: "venv\Scripts\activate.bat is not recognized"
**Fix**: Make sure you're in `d:\scaper` directory
```cmd
cd d:\scaper
```

### Error: "pip: command not found"
**Fix**: Use `python -m pip` instead
```cmd
python -m pip install -r requirements.txt
```

### Error: "Permission denied"
**Fix**: Delete venv and start over
```cmd
rmdir venv /s /q
python -m venv venv
```

### Error: "Python not found"
**Fix**: Make sure Python is installed and in PATH
```cmd
python --version
```
Should show `Python 3.10.x` or higher

---

## 🎯 Once API is Running

Visit in browser: **http://localhost:8000/docs**

Test with curl:
```cmd
curl -X POST http://localhost:8000/api/auto-apply -H "Content-Type: application/json" -d "{\"site_name\":\"olx\",\"filters\":{\"profession\":\"plumber\",\"location\":\"Warsaw\"},\"user\":{\"email\":\"test@example.com\",\"full_name\":\"Jan\",\"phone\":\"+48\"},\"settings\":{\"max_applications\":1}}"
```

---

## 📋 Keep Terminal Open

Once you run `python -m uvicorn ...`, **keep the terminal open** and open a NEW CMD window for other commands:

**Terminal 1** (Keep running):
```cmd
python -m uvicorn app.main:app --reload --port 8000
```

**Terminal 2** (New window for testing):
```cmd
pytest tests -v
```

or

```cmd
curl http://localhost:8000/docs
```

---

## ✅ Success Checklist

- [ ] Opened CMD (not PowerShell)
- [ ] Navigated to `d:\scaper`
- [ ] Cleaned old venv: `rmdir venv /s /q`
- [ ] Created new venv: `python -m venv venv`
- [ ] Activated venv: `venv\Scripts\activate.bat` (shows `(venv)` prefix)
- [ ] Upgraded pip: `python -m pip install --upgrade pip`
- [ ] Installed requirements: `pip install -r requirements.txt`
- [ ] Installed Playwright: `playwright install chromium`
- [ ] Verified: `python -c "from app.main import app; print('✓ Ready!')"`
- [ ] Ran tests: `pytest tests -v` (13 passed)
- [ ] Started API: `python -m uvicorn app.main:app --reload --port 8000`
- [ ] Visited: http://localhost:8000/docs in browser
- [ ] Tested endpoint with curl

✅ **All checked? You're done! System is working!**

