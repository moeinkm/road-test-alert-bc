# Test Fixture System Guide

## Overview
This guide explains the hierarchical fixture system designed to reduce coupling, promote reusability, and minimize refactoring when models change.

## Fixture Hierarchy

### Level 1: Basic Entity Fixtures (Most Reusable)
These are the most fundamental fixtures that create single entities:

```python
# Use these for basic entity creation
test_user(db)           # Creates a basic user
test_package(db)        # Creates a basic package
```

### Level 2: Composite Fixtures (Reuse Level 1)
These combine Level 1 fixtures:

```python
# Use these for common combinations
test_user_with_package(db)     # Returns (user, package)
test_subscription(db)          # Returns subscription (uses test_user, test_package)
```

### Level 3: Complex Scenario Fixtures
These create complete test scenarios:

```python
# Use these for complex test scenarios
test_user_with_subscription(db)           # Returns (user, subscription, package)
test_user_with_multiple_subscriptions(db) # Returns (user, [subscriptions], package)
```

### Level 4: Specialized Fixtures
These are for specific test scenarios:

```python
# Use these for specific test cases
test_active_subscription(db)    # For cancellation tests
test_canceled_subscription(db)  # For history tests
```

## Authentication Fixtures

```python
# Use these for authenticated tests
auth_headers(test_user)         # Returns auth headers
authenticated_client(client, test_user)  # Returns authenticated client
```

## Best Practices

### 1. Use the Most Specific Fixture Available
```python
# ✅ Good: Use specific fixture
def test_cancel_subscription(test_active_subscription, auth_headers):
    subscription = test_active_subscription
    # Test cancellation logic

# ❌ Bad: Create objects manually
def test_cancel_subscription(db, test_user, test_package):
    subscription = TestDataFactory.create_subscription(db, test_user, test_package)
    # This creates coupling and duplication
```

### 2. Reuse Fixtures Instead of Creating New Ones
```python
# ✅ Good: Reuse existing fixtures
def test_subscription_creation(test_user, test_package):
    # Use the provided fixtures

# ❌ Bad: Create new fixtures for same purpose
@pytest.fixture
def my_test_user(db):
    return TestDataFactory.create_user(db)  # Duplicates test_user
```

### 3. Use Factory Methods for One-off Objects
```python
# ✅ Good: Use factory for one-off objects
def test_special_case(db, test_user):
    special_package = TestDataFactory.create_package(
        db, name="Special Package", price=Decimal("99.99")
    )
    # Test special case

# ❌ Bad: Create fixture for one-off use
@pytest.fixture
def special_package(db):
    return TestDataFactory.create_package(db, name="Special Package")
```

## Migration Guide

### From Manual Object Creation
```python
# Before (coupled to model structure)
def test_something(db):
    user = User(email="test@example.com", hashed_password="...")
    package = Package(name="Test", price=Decimal("29.99"))
    subscription = Subscription(user_id=user.id, package_id=package.id)
    db.add_all([user, package, subscription])
    db.commit()

# After (uses fixtures)
def test_something(test_user_with_subscription):
    user, subscription, package = test_user_with_subscription
    # Test logic
```

### From Direct Factory Calls
```python
# Before (repetitive)
def test_something(db, test_user):
    package = TestDataFactory.create_package(db)
    subscription = TestDataFactory.create_subscription(db, test_user, package)

# After (uses composite fixture)
def test_something(test_subscription):
    subscription = test_subscription
    # Test logic
```

## Benefits

1. **Reduced Coupling**: Tests don't depend on model structure details
2. **Reusability**: Fixtures can be reused across multiple tests
3. **Maintainability**: Changes to models only require updating factories
4. **Isolation**: Each test gets fresh, isolated data
5. **Consistency**: All tests use the same data creation patterns

## When to Create New Fixtures

Only create new fixtures when:
1. You need the same combination in 3+ tests
2. The combination is complex (3+ entities)
3. The combination has specific configuration requirements

Otherwise, use existing fixtures or factory methods directly.




