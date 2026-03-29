# Windows PowerShell Execution Policy Fix

## Problem
- PowerShell execution policy is blocking script execution
- venv activation script won't run
- venv creation copy failed

## Solution: Use CMD (Command Prompt) Instead

PowerShell on Windows has strict execution policies. **CMD is simpler and works without issues.**

---

## ✅ Steps to Fix (Use CMD)

### Step 1: Open CMD (Not PowerShell)
Press `Win + R`, type `cmd`, press Enter.

### Step 2: Navigate to project
```cmd
cd d:\scaper
```

### Step 3: Remove old venv (if exists)
```cmd
rmdir venv /s /q
```

### Step 4: Create new venv
```cmd
python -m venv venv
```

### Step 5: Activate venv (in CMD)
```cmd
venv\Scripts\activate.bat
```

**You should see**: `(venv)` prefix in command line
```
(venv) D:\scaper>
```

### Step 6: Upgrade pip
```cmd
python -m pip install --upgrade pip
```

### Step 7: Install requirements
```cmd
pip install -r requirements.txt
```

### Step 8: Install Playwright browser
```cmd
playwright install chromium
```

### Step 9: Verify it works
```cmd
python -c "from app.main import app; print('✓ System ready!')"
```

### Step 10: Run tests
```cmd
pytest tests -v
```

### Step 11: Start API
```cmd
uvicorn app.main:app --reload --port 8000
```

---

## 🔧 If CMD Still Has Issues

### Option A: Bypass PowerShell Policy (Quick Fix)
If you prefer PowerShell, open as Administrator and run:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

Then you can use:
```powershell
venv\Scripts\Activate.ps1
```

### Option B: Use Python directly (No venv activation needed)
```cmd
python -m pip install -r requirements.txt
python -m pytest tests -v
python -m uvicorn app.main:app --reload --port 8000
```

---

## 📝 Summary

| Tool | Command | Works? |
|------|---------|--------|
| **CMD** (Recommended) | `venv\Scripts\activate.bat` | ✅ YES |
| **PowerShell** (Default) | `venv\Scripts\Activate.ps1` | ❌ Blocked by policy |
| **Python** (Always works) | `python -m pip ...` | ✅ YES |

**Recommendation**: Use **CMD** for simplicity, or run Python commands directly with `python -m`.

