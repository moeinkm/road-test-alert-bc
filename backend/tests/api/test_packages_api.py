from fastapi.testclient import TestClient


class TestPackagesAPI:
    """Test suite for packages API endpoints."""

    def test_get_packages_returns_available_packages(self, unauthenticated_client: TestClient, package):
        """Test that packages endpoint returns available subscription packages."""
        response = unauthenticated_client.get("/api/v1/packages")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        
        # Verify package structure without being too specific about values
        package = data[0]
        assert "name" in package
        assert "price" in package
        assert "stripe_price_id" in package
        assert "description" in package

    def test_get_packages_handles_empty_state(self, unauthenticated_client: TestClient):
        """Test that packages endpoint handles empty state gracefully."""
        response = unauthenticated_client.get("/api/v1/packages")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 0
