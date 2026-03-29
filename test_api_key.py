#!/usr/bin/env python3
"""Quick test to verify API key is loaded."""

import os
import sys
from dotenv import load_dotenv

# Load .env file explicitly
load_dotenv()

print("=" * 60)
print("API KEY LOADING DEBUG")
print("=" * 60)

# Test 1: Direct os.getenv
key_from_env = os.getenv("SILICONFLOW_API_KEY")
print(f"\n1. os.getenv('SILICONFLOW_API_KEY'):")
print(f"   Value: {key_from_env}")
print(f"   Status: {'✅ FOUND' if key_from_env else '❌ NOT FOUND'}")

# Test 2: Via Pydantic settings
from app.config import settings
print(f"\n2. settings.siliconflow_api_key:")
print(f"   Value: {settings.siliconflow_api_key}")
print(f"   Status: {'✅ FOUND' if settings.siliconflow_api_key else '❌ NOT FOUND'}")

# Test 3: Via AIService initialization
from app.core.ai_service import AIService
print(f"\n3. AIService initialization:")
ai = AIService()
print(f"   api_key set: {'✅ YES' if ai.api_key else '❌ NO'}")
print(f"   Last 10 chars: {...ai.api_key[-10:] if ai.api_key else 'N/A'}")

print("\n" + "=" * 60)
