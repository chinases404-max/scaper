import pytest

from app.core.ai_service import AIService, AIServiceError


def test_extract_json_fallback_on_invalid():
    svc = AIService()
    with pytest.raises(AIServiceError):
        svc._extract_json("not json")


def test_sanitize_template_shapes():
    svc = AIService()
    out = svc._sanitize_template({"form": {"fields": "bad"}, "confidence": "0.7"})
    assert isinstance(out["form"]["fields"], list)
    assert out["confidence"] == 0.7


@pytest.mark.asyncio
async def test_analyze_without_api_key(monkeypatch):
    monkeypatch.setenv("SILICONFLOW_API_KEY", "")
    svc = AIService()
    with pytest.raises(AIServiceError):
        await svc.analyze_job_page("<html></html>")

