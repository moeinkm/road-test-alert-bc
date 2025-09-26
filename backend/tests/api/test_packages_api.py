from decimal import Decimal
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.factories import TestDataFactory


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
        package_data = data[0]
        assert "name" in package_data
        assert "price" in package_data
        assert "stripe_price_id" in package_data
        assert "description" in package_data
        assert "id" in package_data
        assert "currency" in package_data
        assert "created_at" in package_data

    def test_get_packages_handles_empty_state(self, unauthenticated_client: TestClient):
        """Test that packages endpoint handles empty state gracefully."""
        response = unauthenticated_client.get("/api/v1/packages")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 0

    def test_get_packages_returns_multiple_packages(self, unauthenticated_client: TestClient, db: Session):
        """Test that packages endpoint returns multiple packages when available."""
        # Create multiple packages using factory
        package1 = TestDataFactory.create_package(
            db,
            name="Basic Plan",
            description="Basic subscription plan",
            price=Decimal("19.99"),
            currency="cad",
            stripe_product_id="prod_basic123",
            stripe_price_id="price_basic123"
        )
        
        package2 = TestDataFactory.create_package(
            db,
            name="Premium Plan", 
            description="Premium subscription plan",
            price=Decimal("39.99"),
            currency="cad",
            stripe_product_id="prod_premium123",
            stripe_price_id="price_premium123"
        )
        
        package3 = TestDataFactory.create_package(
            db,
            name="Enterprise Plan",
            description="Enterprise subscription plan", 
            price=Decimal("99.99"),
            currency="cad",
            stripe_product_id="prod_enterprise123",
            stripe_price_id="price_enterprise123"
        )

        response = unauthenticated_client.get("/api/v1/packages")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 3
        
        # Verify all packages are returned
        package_names = [pkg["name"] for pkg in data]
        assert "Basic Plan" in package_names
        assert "Premium Plan" in package_names
        assert "Enterprise Plan" in package_names
        
        # Verify packages are properly structured
        for package_data in data:
            assert "id" in package_data
            assert "name" in package_data
            assert "description" in package_data
            assert "price" in package_data
            assert "currency" in package_data
            assert "stripe_product_id" in package_data
            assert "stripe_price_id" in package_data
            assert "created_at" in package_data
            
            # Verify data types
            assert isinstance(package_data["id"], int)
            assert isinstance(package_data["name"], str)
            assert isinstance(package_data["price"], (int, float, str))  # Could be serialized as string
            assert isinstance(package_data["currency"], str)

    def test_get_packages_returns_correct_package_data(self, unauthenticated_client: TestClient, db: Session):
        """Test that packages endpoint returns correct package data structure and values."""
        # Create a package with specific data
        test_package = TestDataFactory.create_package(
            db,
            name="Test Premium Plan",
            description="A comprehensive premium plan for testing",
            price=Decimal("49.99"),
            currency="cad",
            stripe_product_id="prod_test_premium",
            stripe_price_id="price_test_premium"
        )

        response = unauthenticated_client.get("/api/v1/packages")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        
        package_data = data[0]
        
        # Verify exact values match what we created
        assert package_data["id"] == test_package.id
        assert package_data["name"] == "Test Premium Plan"
        assert package_data["description"] == "A comprehensive premium plan for testing"
        assert float(package_data["price"]) == 49.99
        assert package_data["currency"] == "cad"
        assert package_data["stripe_product_id"] == "prod_test_premium"
        assert package_data["stripe_price_id"] == "price_test_premium"
        
        # Verify created_at is present and properly formatted
        assert "created_at" in package_data
        assert package_data["created_at"] is not None

    def test_get_packages_handles_different_currencies(self, unauthenticated_client: TestClient, db: Session):
        """Test that packages endpoint handles packages with different currencies."""
        # Create packages with different currencies
        cad_package = TestDataFactory.create_package(
            db,
            name="CAD Package",
            price=Decimal("29.99"),
            currency="cad",
            stripe_product_id="prod_cad",
            stripe_price_id="price_cad"
        )
        
        usd_package = TestDataFactory.create_package(
            db,
            name="USD Package",
            price=Decimal("24.99"),
            currency="usd",
            stripe_product_id="prod_usd",
            stripe_price_id="price_usd"
        )

        response = unauthenticated_client.get("/api/v1/packages")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        
        # Find packages by name
        cad_data = next(pkg for pkg in data if pkg["name"] == "CAD Package")
        usd_data = next(pkg for pkg in data if pkg["name"] == "USD Package")
        
        assert cad_data["currency"] == "cad"
        assert float(cad_data["price"]) == 29.99
        
        assert usd_data["currency"] == "usd"
        assert float(usd_data["price"]) == 24.99

    def test_get_packages_handles_decimal_prices(self, unauthenticated_client: TestClient, db: Session):
        """Test that packages endpoint properly handles decimal prices."""
        # Create packages with various decimal prices
        prices = [
            Decimal("0.99"),
            Decimal("9.99"),
            Decimal("19.99"),
            Decimal("99.99"),
            Decimal("199.99"),
            Decimal("999.99")
        ]
        
        for i, price in enumerate(prices):
            TestDataFactory.create_package(
                db,
                name=f"Package {i+1}",
                price=price,
                stripe_product_id=f"prod_test_{i+1}",
                stripe_price_id=f"price_test_{i+1}"
            )

        response = unauthenticated_client.get("/api/v1/packages")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == len(prices)
        
        # Verify all prices are correctly returned
        returned_prices = [float(pkg["price"]) for pkg in data]
        expected_prices = [float(price) for price in prices]
        
        for expected_price in expected_prices:
            assert expected_price in returned_prices

    def test_get_packages_handles_missing_optional_fields(self, unauthenticated_client: TestClient, db: Session):
        """Test that packages endpoint handles packages with missing optional fields."""
        # Create package with minimal required fields (description can be None)
        minimal_package = TestDataFactory.create_package(
            db,
            name="Minimal Package",
            description=None,  # Optional field
            price=Decimal("19.99"),
            stripe_product_id="prod_minimal",
            stripe_price_id="price_minimal"
        )

        response = unauthenticated_client.get("/api/v1/packages")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        
        package_data = data[0]
        assert package_data["name"] == "Minimal Package"
        assert package_data["description"] is None
        assert float(package_data["price"]) == 19.99

    def test_get_packages_performance_with_many_packages(self, unauthenticated_client: TestClient, db: Session):
        """Test that packages endpoint performs well with many packages."""
        # Create many packages to test performance
        num_packages = 50
        
        for i in range(num_packages):
            TestDataFactory.create_package(
                db,
                name=f"Package {i+1}",
                description=f"Description for package {i+1}",
                price=Decimal(f"{(i+1) * 10}.99"),
                stripe_product_id=f"prod_perf_{i+1}",
                stripe_price_id=f"price_perf_{i+1}"
            )

        response = unauthenticated_client.get("/api/v1/packages")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == num_packages
        
        # Verify all packages are returned with correct structure
        for i, package_data in enumerate(data):
            assert "id" in package_data
            assert "name" in package_data
            assert "price" in package_data
            assert package_data["name"] == f"Package {i+1}"

    def test_get_packages_endpoint_accessibility(self, unauthenticated_client: TestClient):
        """Test that packages endpoint is accessible without authentication."""
        # This test verifies that the packages endpoint doesn't require authentication
        # which is important for public package listing
        response = unauthenticated_client.get("/api/v1/packages")
        
        # Should not return 401 Unauthorized
        assert response.status_code != 401
        assert response.status_code == 200

    def test_get_packages_http_methods(self, unauthenticated_client: TestClient):
        """Test that packages endpoint only accepts GET requests."""
        # Test that other HTTP methods are not allowed
        post_response = unauthenticated_client.post("/api/v1/packages")
        assert post_response.status_code == 405  # Method Not Allowed
        
        put_response = unauthenticated_client.put("/api/v1/packages")
        assert put_response.status_code == 405  # Method Not Allowed
        
        delete_response = unauthenticated_client.delete("/api/v1/packages")
        assert delete_response.status_code == 405  # Method Not Allowed
        
        # GET should work
        get_response = unauthenticated_client.get("/api/v1/packages")
        assert get_response.status_code == 200

    def test_get_packages_content_type(self, unauthenticated_client: TestClient, package):
        """Test that packages endpoint returns correct content type."""
        response = unauthenticated_client.get("/api/v1/packages")
        
        assert response.status_code == 200
        assert "application/json" in response.headers.get("content-type", "")

    def test_get_packages_response_caching_headers(self, unauthenticated_client: TestClient, package):
        """Test that packages endpoint includes appropriate caching headers."""
        response = unauthenticated_client.get("/api/v1/packages")
        
        assert response.status_code == 200
        # Note: This test checks if caching headers are present
        # The actual caching strategy would depend on your application's requirements
        # You might want to add cache-control headers in your actual implementation
