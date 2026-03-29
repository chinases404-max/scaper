import pytest

from app.services.proxy import ProxyService


def test_proxy_rotation(monkeypatch):
    monkeypatch.setenv("PROXY_POOL", "http://a:1,http://b:2")
    svc = ProxyService()
    first = svc.get_next_proxy()
    second = svc.get_next_proxy()
    assert first != second


def test_mark_bad(monkeypatch):
    monkeypatch.setenv("PROXY_POOL", "http://a:1")
    svc = ProxyService()
    proxy = svc.get_next_proxy()
    assert proxy is not None
    svc.mark_bad(proxy, cooldown_seconds=999)
    assert svc.get_next_proxy() is None


@pytest.mark.asyncio
async def test_validate_proxy_false_for_invalid():
    svc = ProxyService()
    ok = await svc.validate_proxy("http://invalid:9999")
    assert ok is False

