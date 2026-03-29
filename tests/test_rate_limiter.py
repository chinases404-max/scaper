import pytest

from app.services.rate_limiter import RateLimiter


@pytest.mark.asyncio
async def test_rate_limiter_records_requests():
    rl = RateLimiter()
    await rl.wait_if_needed("example.com", limit=10)
    await rl.wait_if_needed("example.com", limit=10)
    assert len(rl.requests["example.com"]) == 2

