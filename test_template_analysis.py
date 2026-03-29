import httpx
import json

payload = {
    'site_name': 'olx',
    'filters': {
        'profession': 'plumber',
        'location': 'Warsaw',
        'experience': 'junior',
        'employment_type': 'full_time'
    },
    'user': {
        'email': 'test@example.com',
        'full_name': 'Ivan Petrov',
        'phone': '+48123456789',
        'resume_url': 'https://example.com/cv.pdf',
        'experience_years': 3,
        'skills': ['plumbing', 'repair']
    },
    'settings': {
        'max_applications': 2,
        'delay_between': 2,
        'stop_on_captcha': False
    }
}

print("\n" + "="*60)
print("TESTING AUTO-APPLY ENDPOINT")
print("="*60)
print("\nSending request to http://localhost:8000/api/auto-apply...")

try:
    response = httpx.post('http://localhost:8000/api/auto-apply', json=payload, timeout=60)
    print(f"\n✅ Status: {response.status_code}")
    print("\nResponse:")
    print(json.dumps(response.json(), indent=2))
except Exception as e:
    print(f"\n❌ Error: {e}")

print("\n" + "="*60)
print("Check your API logs above ☝️  for these key messages:")
print("- 'AI API error' = using FALLBACK")
print("- 'analyze_job_page' = using AI ✅")
print("="*60 + "\n")
