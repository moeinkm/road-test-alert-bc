import pytest
from unittest.mock import Mock, patch, MagicMock
from contextlib import contextmanager
import sqlalchemy

from app.db.session import get_db, db_session_as_context, SessionLocal, engine


class TestDatabaseSession:
    """Test cases for database session management."""

    @patch('app.db.session.SessionLocal')
    def test_get_db_success(self, mock_session_local):
        """Test successful database session creation and cleanup."""
        # Mock database session
        mock_db = Mock()
        mock_session_local.return_value = mock_db

        # Test the generator
        db_generator = get_db()
        db = next(db_generator)

        # Assertions
        assert db == mock_db
        mock_session_local.assert_called_once()

        # Test cleanup
        try:
            next(db_generator)
        except StopIteration:
            pass  # Expected when generator is exhausted

        # Verify close was called
        mock_db.close.assert_called_once()

    @patch('app.db.session.SessionLocal')
    def test_get_db_with_exception(self, mock_session_local):
        """Test database session cleanup when exception occurs."""
        # Mock database session
        mock_db = Mock()
        mock_session_local.return_value = mock_db

        # Test the generator with exception
        db_generator = get_db()
        db = next(db_generator)

        # Simulate exception
        try:
            raise Exception("Test exception")
        except Exception:
            # Generator should still clean up
            try:
                next(db_generator)
            except StopIteration:
                pass

        # Verify close was called even after exception
        mock_db.close.assert_called_once()

    @patch('app.db.session.SessionLocal')
    def test_get_db_session_creation_error(self, mock_session_local):
        """Test when session creation fails."""
        # Mock session creation error
        mock_session_local.side_effect = Exception("Session creation failed")

        # Test the generator
        with pytest.raises(Exception, match="Session creation failed"):
            db_generator = get_db()
            next(db_generator)

    @patch('app.db.session.SessionLocal')
    def test_get_db_close_error(self, mock_session_local):
        """Test when session close fails."""
        # Mock database session with close error
        mock_db = Mock()
        mock_db.close.side_effect = Exception("Close failed")
        mock_session_local.return_value = mock_db

        # Test the generator
        db_generator = get_db()
        db = next(db_generator)

        # Test cleanup with close error - should raise the exception
        with pytest.raises(Exception, match="Close failed"):
            try:
                next(db_generator)
            except StopIteration:
                pass

        # Verify close was attempted
        mock_db.close.assert_called_once()

    @patch('app.db.session.SessionLocal')
    def test_db_session_as_context_success(self, mock_session_local):
        """Test successful context manager usage."""
        # Mock database session
        mock_db = Mock()
        mock_session_local.return_value = mock_db

        # Test the context manager
        with db_session_as_context() as db:
            assert db == mock_db

        # Verify close was called (called twice - once by get_db generator, once by context manager)
        assert mock_db.close.call_count == 2

    @patch('app.db.session.SessionLocal')
    def test_db_session_as_context_with_exception(self, mock_session_local):
        """Test context manager cleanup when exception occurs."""
        # Mock database session
        mock_db = Mock()
        mock_session_local.return_value = mock_db

        # Test the context manager with exception
        with pytest.raises(Exception, match="Test exception"):
            with db_session_as_context() as db:
                assert db == mock_db
                raise Exception("Test exception")

        # Verify close was called even after exception (called twice)
        assert mock_db.close.call_count == 2

    @patch('app.db.session.SessionLocal')
    def test_db_session_as_context_session_creation_error(self, mock_session_local):
        """Test context manager when session creation fails."""
        # Mock session creation error
        mock_session_local.side_effect = Exception("Session creation failed")

        # Test the context manager
        with pytest.raises(Exception, match="Session creation failed"):
            with db_session_as_context() as db:
                pass

    @patch('app.db.session.SessionLocal')
    def test_db_session_as_context_close_error(self, mock_session_local):
        """Test context manager when close fails."""
        # Mock database session with close error
        mock_db = Mock()
        mock_db.close.side_effect = Exception("Close failed")
        mock_session_local.return_value = mock_db

        # Test the context manager
        with pytest.raises(Exception, match="Close failed"):
            with db_session_as_context() as db:
                pass

    @patch('app.db.session.SessionLocal')
    def test_multiple_get_db_calls(self, mock_session_local):
        """Test multiple get_db calls create separate sessions."""
        # Mock database sessions
        mock_db1 = Mock()
        mock_db2 = Mock()
        mock_session_local.side_effect = [mock_db1, mock_db2]

        # Test multiple calls
        db_generator1 = get_db()
        db1 = next(db_generator1)

        db_generator2 = get_db()
        db2 = next(db_generator2)

        # Assertions
        assert db1 == mock_db1
        assert db2 == mock_db2
        assert mock_session_local.call_count == 2

        # Cleanup
        try:
            next(db_generator1)
        except StopIteration:
            pass

        try:
            next(db_generator2)
        except StopIteration:
            pass

        # Verify both sessions were closed
        mock_db1.close.assert_called_once()
        mock_db2.close.assert_called_once()

    @patch('app.db.session.SessionLocal')
    def test_db_session_as_context_nested_usage(self, mock_session_local):
        """Test nested context manager usage."""
        # Mock database sessions
        mock_db1 = Mock()
        mock_db2 = Mock()
        mock_session_local.side_effect = [mock_db1, mock_db2]

        # Test nested context managers
        with db_session_as_context() as db1:
            assert db1 == mock_db1
            with db_session_as_context() as db2:
                assert db2 == mock_db2

        # Verify both sessions were closed (each called twice)
        assert mock_db1.close.call_count == 2
        assert mock_db2.close.call_count == 2

    @patch('app.db.session.SessionLocal')
    def test_get_db_generator_exhaustion(self, mock_session_local):
        """Test that get_db generator can be exhausted properly."""
        # Mock database session
        mock_db = Mock()
        mock_session_local.return_value = mock_db

        # Test generator exhaustion
        db_generator = get_db()
        db = next(db_generator)

        # Exhaust the generator
        with pytest.raises(StopIteration):
            next(db_generator)

        # Verify close was called
        mock_db.close.assert_called_once()

    @patch('app.db.session.SessionLocal')
    def test_get_db_with_commit_and_rollback(self, mock_session_local):
        """Test get_db with commit and rollback operations."""
        # Mock database session
        mock_db = Mock()
        mock_session_local.return_value = mock_db

        # Test the generator
        db_generator = get_db()
        db = next(db_generator)

        # Simulate database operations
        db.commit()
        db.rollback()

        # Cleanup
        try:
            next(db_generator)
        except StopIteration:
            pass

        # Verify operations were called
        mock_db.commit.assert_called_once()
        mock_db.rollback.assert_called_once()
        mock_db.close.assert_called_once()

    @patch('app.db.session.SessionLocal')
    def test_db_session_as_context_with_operations(self, mock_session_local):
        """Test context manager with database operations."""
        # Mock database session
        mock_db = Mock()
        mock_session_local.return_value = mock_db

        # Test the context manager with operations
        with db_session_as_context() as db:
            db.add("test_object")
            db.commit()
            db.rollback()

        # Verify operations were called
        mock_db.add.assert_called_once_with("test_object")
        mock_db.commit.assert_called_once()
        mock_db.rollback.assert_called_once()
        assert mock_db.close.call_count == 2

    @patch('app.db.session.SessionLocal')
    def test_get_db_with_query_operations(self, mock_session_local):
        """Test get_db with query operations."""
        # Mock database session
        mock_db = Mock()
        mock_query = Mock()
        mock_filtered_query = Mock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_filtered_query
        mock_filtered_query.first.return_value = "test_result"
        mock_session_local.return_value = mock_db

        # Test the generator
        db_generator = get_db()
        db = next(db_generator)

        # Simulate query operations
        result = db.query("TestModel").filter("id == 1").first()

        # Cleanup
        try:
            next(db_generator)
        except StopIteration:
            pass

        # Verify query was executed
        mock_db.query.assert_called_once_with("TestModel")
        mock_query.filter.assert_called_once_with("id == 1")
        mock_filtered_query.first.assert_called_once()
        mock_db.close.assert_called_once()

    @patch('app.db.session.SessionLocal')
    def test_db_session_as_context_with_query_operations(self, mock_session_local):
        """Test context manager with query operations."""
        # Mock database session
        mock_db = Mock()
        mock_query = Mock()
        mock_filtered_query = Mock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_filtered_query
        mock_filtered_query.all.return_value = ["test_result1", "test_result2"]
        mock_session_local.return_value = mock_db

        # Test the context manager with query operations
        with db_session_as_context() as db:
            result = db.query("TestModel").filter("id == 1").all()

        # Verify query was executed
        mock_db.query.assert_called_once_with("TestModel")
        mock_query.filter.assert_called_once_with("id == 1")
        mock_filtered_query.all.assert_called_once()
        assert mock_db.close.call_count == 2
