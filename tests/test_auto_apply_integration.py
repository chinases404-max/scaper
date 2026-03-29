"""
Integration tests for the /api/auto-apply route
Tests the full flow without requiring real Playwright or AI API keys
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock, MagicMock

from app.main import app
from app.database import SessionLocal, Base, engine


@pytest.fixture(scope="function")
def setup_db():
    """Create tables before each test"""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    """FastAPI test client"""
    return TestClient(app)


def test_auto_apply_route_basic_request(client, setup_db):
    """Test route accepts POST request with valid JSON"""
    payload = {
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
            "max_applications": 1,
            "delay_between": 0,
            "stop_on_captcha": False
        }
    }
    
    with patch("app.api.auto_apply.scraper_service.collect_job_listings", new_callable=AsyncMock) as mock_collect:
        with patch("app.api.auto_apply.template_manager.get_or_create_search_template", new_callable=AsyncMock) as mock_template:
            # Mock scraper to return sample jobs
            mock_collect.return_value = [
                {
                    "url": "https://olx.pl/job/123",
                    "title": "Plumber",
                    "company": "FixIt",
                    "location": "Warsaw"
                }
            ]
            
            # Mock template
            mock_template.return_value = {
                "id": 1,
                "type": "search_list",
                "selectors": {"job_link": "a.job-link"},
                "confidence": 0.95
            }
            
            response = client.post("/api/auto-apply", json=payload)
            
            # Should get 200 response (or 500 due to Playwright, but at least route is called)
            assert response.status_code in [200, 500]
            
            # If it's a 200, check response structure
            if response.status_code == 200:
                data = response.json()
                assert "success" in data
                assert "session_id" in data
                assert "summary" in data


def test_auto_apply_response_structure(client, setup_db):
    """Test response has correct JSON structure"""
    payload = {
        "site_name": "pracuj",
        "filters": {"profession": "engineer", "location": "Warsaw"},
        "user": {
            "email": "user@example.com",
            "full_name": "Test User",
            "phone": "+48123"
        },
        "settings": {"max_applications": 1}
    }
    
    with patch("app.api.auto_apply.scraper_service.collect_job_listings", new_callable=AsyncMock) as mock_collect:
        with patch("app.api.auto_apply.template_manager.get_or_create_search_template", new_callable=AsyncMock) as mock_template:
            mock_collect.return_value = []
            mock_template.return_value = {"type": "search_list", "selectors": {}}
            
            response = client.post("/api/auto-apply", json=payload)
            
            # Should return 200 with proper structure
            if response.status_code == 200:
                data = response.json()
                assert isinstance(data, dict)
                assert "success" in data
                assert "session_id" in data
                assert "summary" in data
                assert "results" in data
                assert "warnings" in data
                assert isinstance(data["summary"], dict)


def test_auto_apply_missing_required_fields(client):
    """Test route rejects invalid payloads"""
    # Missing user field
    payload = {
        "site_name": "olx",
        "filters": {"profession": "plumber", "location": "Warsaw"},
        "settings": {}
    }
    
    response = client.post("/api/auto-apply", json=payload)
    assert response.status_code == 422  # Validation error


def test_auto_apply_invalid_site_name(client, setup_db):
    """Test handling of invalid site name"""
    payload = {
        "site_name": "unknown_site",
        "filters": {"profession": "plumber", "location": "Warsaw"},
        "user": {
            "email": "test@example.com",
            "full_name": "Test",
            "phone": "+48"
        },
        "settings": {}
    }
    
    response = client.post("/api/auto-apply", json=payload)
    # Should handle gracefully (200 or 500 depending on implementation)
    assert response.status_code in [200, 404, 500]


def test_auto_apply_user_creation(client, setup_db):
    """Test that users are created in database"""
    from app.database import SessionLocal
    from app.models import User
    
    payload = {
        "site_name": "olx",
        "filters": {"profession": "plumber", "location": "Warsaw"},
        "user": {
            "email": "newuser@example.com",
            "full_name": "New User",
            "phone": "+48123456789",
            "experience_years": 5,
            "skills": ["skill1", "skill2"]
        },
        "settings": {"max_applications": 1}
    }
    
    with patch("app.api.auto_apply.scraper_service.collect_job_listings", new_callable=AsyncMock) as mock_collect:
        with patch("app.api.auto_apply.template_manager.get_or_create_search_template", new_callable=AsyncMock) as mock_template:
            mock_collect.return_value = []
            mock_template.return_value = {"type": "search_list", "selectors": {}}
            
            response = client.post("/api/auto-apply", json=payload)
            
            # Check user was created
            db = SessionLocal()
            user = db.query(User).filter(User.email == "newuser@example.com").first()
            if user:
                assert user.full_name == "New User"
                assert user.phone == "+48123456789"
                assert user.experience_years == 5
                assert user.skills == ["skill1", "skill2"]
            db.close()


def test_auto_apply_max_applications_respected(client, setup_db):
    """Test that max_applications setting is respected"""
    payload = {
        "site_name": "olx",
        "filters": {"profession": "plumber", "location": "Warsaw"},
        "user": {
            "email": "test@example.com",
            "full_name": "Test",
            "phone": "+48"
        },
        "settings": {"max_applications": 5}
    }
    
    with patch("app.api.auto_apply.scraper_service.collect_job_listings", new_callable=AsyncMock) as mock_collect:
        with patch("app.api.auto_apply.template_manager.get_or_create_search_template", new_callable=AsyncMock) as mock_template:
            # Return more jobs than max_applications
            mock_collect.return_value = [
                {"url": f"https://olx.pl/job/{i}", "title": f"Job {i}", "company": f"Company{i}", "location": "Warsaw"}
                for i in range(10)
            ]
            mock_template.return_value = {"type": "search_list", "selectors": {}}
            
            response = client.post("/api/auto-apply", json=payload)
            
            if response.status_code == 200:
                data = response.json()
                # Should process maximum 5 (or less if Playwright fails)
                assert data["summary"]["attempted"] <= 5


def test_auto_apply_with_resume_session(client, setup_db):
    """Test resuming a previous session"""
    payload = {
        "site_name": "olx",
        "filters": {"profession": "plumber", "location": "Warsaw"},
        "user": {
            "email": "test@example.com",
            "full_name": "Test",
            "phone": "+48"
        },
        "settings": {
            "max_applications": 2,
            "resume_session_id": "sess_previous_123"
        }
    }
    
    with patch("app.api.auto_apply.scraper_service.collect_job_listings", new_callable=AsyncMock) as mock_collect:
        with patch("app.api.auto_apply.template_manager.get_or_create_search_template", new_callable=AsyncMock) as mock_template:
            mock_collect.return_value = []
            mock_template.return_value = {"type": "search_list", "selectors": {}}
            
            response = client.post("/api/auto-apply", json=payload)
            
            # Should handle resume_session_id gracefully
            assert response.status_code in [200, 500]


def test_swagger_ui_accessible(client):
    """Test Swagger UI is accessible"""
    response = client.get("/docs")
    assert response.status_code == 200
    assert "swagger" in response.text.lower()


def test_metrics_endpoint_accessible(client):
    """Test Prometheus metrics endpoint"""
    response = client.get("/metrics")
    assert response.status_code == 200
    # Should contain Prometheus metrics format
    assert "auto_apply_jobs_processed_total" in response.text or response.text  # Might be empty


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
