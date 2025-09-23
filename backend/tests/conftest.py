from urllib.parse import urljoin
from decimal import Decimal
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import create_access_token
from app.db.base import Base
from app.main import app
from app.db.session import get_db
from app.models import Center, Lead, Package, User, Subscription
from app.models.subscription import SubscriptionStatus
from .factories import TestDataFactory, create_test_user_with_multiple_subscriptions


# Use an test dedicated database for testing
SQLALCHEMY_DATABASE_URL = settings.TEST_DATABASE_URL

engine = create_engine(SQLALCHEMY_DATABASE_URL)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db():
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def unauthenticated_client(db):
    """Create a test client without authentication."""
    def override_get_db():
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client




@pytest.fixture(scope="function")
def centers(db):
    centers = [
        Center(
            id=69,
            name="Center 1",
            pos_id=69,
            address="69 Poshti Street",
            city="No Town",
            url="http://sag.sag",
            postal_code="69",
            lat=69,
            lng=69,
        ),
        Center(
            id=85,
            name="Center 2",
            pos_id=85,
            address="85 Poshti Alley",
            city="Shahre No",
            url="http://gav.gov",
            postal_code="85",
            lat=85,
            lng=85,
        ),
        Center(
            id=6985,
            name="Center 3",
            pos_id=6985,
            address="Addresse Pedaret",
            city="Mahalle Zendegi Pedaret",
            url="http://khar.khar",
            postal_code="6985",
            lat=6985,
            lng=6985,
        ),
    ]
    db.add_all(centers)
    db.commit()

    return centers


@pytest.fixture(scope="function")
def existing_lead(db):
    lead = Lead(email="existing@example.com")
    db.add(lead)
    db.commit()

    return lead


@pytest.fixture
def get_url():
    """Fixture to generate full URL for named endpoints."""
    def _get_url(name: str) -> str:
        return urljoin(settings.API_V1_STR, app.url_path_for(name))
    return _get_url


# =============================================================================
# HIERARCHICAL FIXTURE SYSTEM FOR REDUCED COUPLING AND REUSABILITY
# =============================================================================

# =============================================================================
# BASIC ENTITY FIXTURES (Most Reusable)
# =============================================================================
@pytest.fixture(scope="function")
def user(db):
    """Create a basic user entity."""
    return TestDataFactory.create_user(db)


@pytest.fixture(scope="function")
def package(db):
    """Create a basic package entity."""
    return TestDataFactory.create_package(db)


# =============================================================================
# COMPOSITE FIXTURES (Reuse basic entity fixtures)
# =============================================================================
@pytest.fixture(scope="function")
def user_with_package(db, user, package):
    """Create a user with a package."""
    return user, package


@pytest.fixture(scope="function")
def subscription(db, user, package):
    """Create a basic subscription."""
    return TestDataFactory.create_subscription(db, user, package)


# =============================================================================
# COMPLEX SCENARIO FIXTURES (Reuse basic and composite fixtures)
# =============================================================================
@pytest.fixture(scope="function")
def user_with_subscription(db, user, package):
    """Create a user with an active subscription."""
    subscription = TestDataFactory.create_subscription(db, user, package)
    return user, subscription, package


@pytest.fixture(scope="function")
def user_with_multiple_subscriptions(db, user, package):
    """Create a user with multiple subscriptions."""
    return create_test_user_with_multiple_subscriptions(db, count=2)


# =============================================================================
# SPECIALIZED FIXTURES (For specific test scenarios)
# =============================================================================
@pytest.fixture(scope="function")
def active_subscription(db, user, package):
    """Create an active subscription for cancellation tests."""
    return TestDataFactory.create_subscription(
        db, user, package, 
        status=SubscriptionStatus.ACTIVE,
        stripe_subscription_id="sub_cancel_test"
    )


@pytest.fixture(scope="function")
def canceled_subscription(db, user, package):
    """Create a canceled subscription for history tests."""
    return TestDataFactory.create_subscription(
        db, user, package,
        status=SubscriptionStatus.CANCELED,
        stripe_subscription_id="sub_canceled_test"
    )


@pytest.fixture(scope="function")
def webhook_subscription(db, user, package):
    """Create a subscription for webhook tests with specific Stripe IDs."""
    return TestDataFactory.create_subscription(
        db, user, package,
        stripe_subscription_id="sub_test123",
        stripe_customer_id="cus_test123",
        status=SubscriptionStatus.ACTIVE
    )


# =============================================================================
# AUTHENTICATION FIXTURES (Reuse user fixtures)
# =============================================================================
@pytest.fixture(scope="function")
def auth_headers(user):
    """Create authentication headers for a user."""
    token = create_access_token(data={"sub": str(user.id)})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="function")
def authenticated_client(unauthenticated_client, auth_headers):
    """Create a client with authentication for a user."""
    unauthenticated_client.headers.update(auth_headers)
    return unauthenticated_client


@pytest.fixture(scope="function")
def client_with_user(unauthenticated_client, user, auth_headers):
    """Create a client with authentication for a specific user."""
    unauthenticated_client.headers.update(auth_headers)
    return unauthenticated_client, user


@pytest.fixture(scope="function")
def client_with_subscription(unauthenticated_client, user_with_subscription, auth_headers):
    """Create a client with authentication for a user who has a subscription."""
    unauthenticated_client.headers.update(auth_headers)
    user, subscription, package = user_with_subscription
    return unauthenticated_client, user, subscription, package


# =============================================================================
# MOCK FIXTURES
# =============================================================================
@pytest.fixture(scope="function")
def mock_stripe():
    """Mock Stripe service for testing."""
    with patch('app.crud.crud_subscription.stripe') as mock:
        yield mock


