"""
Smoke tests - Basic health and API endpoint checks.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    """Test the health endpoint returns 200."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "MultimodalDocIntake"


@pytest.mark.asyncio
async def test_list_documents_empty(client: AsyncClient):
    """Test listing documents when database is empty."""
    response = await client.get("/api/v1/documents/")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 0
    assert data["documents"] == []


@pytest.mark.asyncio
async def test_review_queue_empty(client: AsyncClient):
    """Test review queue when empty."""
    response = await client.get("/api/v1/review/queue")
    assert response.status_code == 200
    data = response.json()
    assert data["total_pending"] == 0


@pytest.mark.asyncio
async def test_upload_invalid_extension(client: AsyncClient):
    """Test uploading a file with invalid extension."""
    from io import BytesIO

    response = await client.post(
        "/api/v1/documents/upload",
        files={"file": ("test.exe", BytesIO(b"fake"), "application/octet-stream")},
        data={"priority": "medium", "tags": ""},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_get_nonexistent_document(client: AsyncClient):
    """Test getting a document that doesn't exist."""
    import uuid

    response = await client.get(f"/api/v1/documents/{uuid.uuid4()}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_analytics_summary(client: AsyncClient):
    """Test analytics summary endpoint."""
    response = await client.get("/api/v1/analytics/summary")
    assert response.status_code == 200
    data = response.json()
    assert "total_documents" in data
    assert "avg_confidence" in data
