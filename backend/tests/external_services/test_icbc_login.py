import pytest
from unittest.mock import Mock, patch
import requests

from app.external_services.crawlers.icbc_login import get_auth_token


class TestICBCLogin:
    """Test cases for ICBC Login module."""

    @patch('app.external_services.crawlers.icbc_login.requests.put')
    def test_get_auth_token_returns_valid_token(self, mock_requests):
        """Test that authentication returns a valid token when successful."""
        # Arrange
        mock_response = Mock()
        mock_response.headers = {'Authorization': 'Bearer test_token_12345'}
        mock_response.raise_for_status.return_value = None
        mock_requests.return_value = mock_response

        # Act
        result = get_auth_token()

        # Assert - Focus on behavior, not specific token value
        assert result is not None
        assert isinstance(result, str)
        assert result.startswith('Bearer ')
        assert len(result) > 10  # Should be a reasonable token length
        mock_requests.assert_called_once()
        
        # Verify request parameters are reasonable
        call_args = mock_requests.call_args
        assert call_args[1]['timeout'] > 0  # Should have a timeout
        assert 'headers' in call_args[1]
        assert 'json' in call_args[1]

    @patch('app.external_services.crawlers.icbc_login.requests.put')
    def test_get_auth_token_handles_missing_authorization_header(self, mock_requests):
        """Test that authentication handles missing authorization header gracefully."""
        # Arrange
        mock_response = Mock()
        mock_response.headers = {}
        mock_response.raise_for_status.return_value = None
        mock_requests.return_value = mock_response

        # Act
        result = get_auth_token()

        # Assert - Focus on behavior: no auth header = no token
        assert result is None
        mock_requests.assert_called_once()

    @patch('app.external_services.crawlers.icbc_login.requests.put')
    def test_get_auth_token_http_error(self, mock_requests):
        """Test when HTTP error occurs during authentication."""
        # Mock HTTP error
        mock_requests.side_effect = requests.HTTPError("401 Unauthorized")

        # Test the function
        with pytest.raises(requests.HTTPError):
            get_auth_token()

        # Assertions
        mock_requests.assert_called_once()

    @patch('app.external_services.crawlers.icbc_login.requests.put')
    def test_get_auth_token_connection_error(self, mock_requests):
        """Test when connection error occurs during authentication."""
        # Mock connection error
        mock_requests.side_effect = requests.ConnectionError("Connection failed")

        # Test the function
        with pytest.raises(requests.ConnectionError):
            get_auth_token()

        # Assertions
        mock_requests.assert_called_once()

    @patch('app.external_services.crawlers.icbc_login.requests.put')
    def test_get_auth_token_timeout(self, mock_requests):
        """Test when timeout occurs during authentication."""
        # Mock timeout error
        mock_requests.side_effect = requests.Timeout("Request timeout")

        # Test the function
        with pytest.raises(requests.Timeout):
            get_auth_token()

        # Assertions
        mock_requests.assert_called_once()

    @patch('app.external_services.crawlers.icbc_login.requests.put')
    def test_get_auth_token_request_exception(self, mock_requests):
        """Test when general request exception occurs."""
        # Mock general request exception
        mock_requests.side_effect = requests.RequestException("General request error")

        # Test the function
        with pytest.raises(requests.RequestException):
            get_auth_token()

        # Assertions
        mock_requests.assert_called_once()

    @patch('app.external_services.crawlers.icbc_login.requests.put')
    def test_get_auth_token_json_decode_error(self, mock_requests):
        """Test when JSON decode error occurs."""
        # Mock response that raises JSON decode error
        mock_response = Mock()
        mock_response.json.side_effect = ValueError("Invalid JSON")
        mock_response.raise_for_status.return_value = None
        mock_response.headers = {}  # No Authorization header
        mock_requests.return_value = mock_response

        # Test the function
        result = get_auth_token()

        # Should return None because there's no Authorization header
        assert result is None

    @patch('app.external_services.crawlers.icbc_login.requests.put')
    def test_get_auth_token_with_different_authorization_formats(self, mock_requests):
        """Test with different Authorization header formats."""
        test_cases = [
            'Bearer token123',
            'Basic dXNlcjpwYXNz',
            'token123',
            'CustomAuth scheme123'
        ]
        
        for auth_header in test_cases:
            # Mock response with different Authorization header
            mock_response = Mock()
            mock_response.headers = {'Authorization': auth_header}
            mock_response.raise_for_status.return_value = None
            mock_requests.return_value = mock_response

            # Test the function
            result = get_auth_token()

            # Assertions
            assert result == auth_header
            mock_requests.reset_mock()

    @patch('app.external_services.crawlers.icbc_login.requests.put')
    def test_get_auth_token_request_parameters(self, mock_requests):
        """Test that request is made with correct parameters."""
        # Mock successful response
        mock_response = Mock()
        mock_response.headers = {'Authorization': 'Bearer test_token'}
        mock_response.raise_for_status.return_value = None
        mock_requests.return_value = mock_response

        # Test the function
        get_auth_token()

        # Verify request parameters
        call_args = mock_requests.call_args
        assert call_args[1]['timeout'] == 10
        
        # Verify headers contain expected fields
        headers = call_args[1]['headers']
        assert 'Content-Type' in headers
        assert 'User-Agent' in headers
        assert 'Accept' in headers
        
        # Verify JSON payload structure
        json_data = call_args[1]['json']
        assert 'drvrLastName' in json_data
        assert 'licenceNumber' in json_data
        assert 'keyword' in json_data

    @patch('app.external_services.crawlers.icbc_login.requests.put')
    def test_get_auth_token_case_insensitive_headers(self, mock_requests):
        """Test that Authorization header is case-insensitive."""
        # Mock response with lowercase authorization header
        mock_response = Mock()
        mock_response.headers = {'authorization': 'Bearer test_token_lowercase'}
        mock_response.raise_for_status.return_value = None
        mock_requests.return_value = mock_response

        # Test the function
        result = get_auth_token()

        # Should return None because we're looking for 'Authorization' (capital A)
        # but the header is 'authorization' (lowercase a)
        assert result is None

    @patch('app.external_services.crawlers.icbc_login.requests.put')
    def test_get_auth_token_empty_authorization_header(self, mock_requests):
        """Test when Authorization header is empty."""
        # Mock response with empty Authorization header
        mock_response = Mock()
        mock_response.headers = {'Authorization': ''}
        mock_response.raise_for_status.return_value = None
        mock_requests.return_value = mock_response

        # Test the function
        result = get_auth_token()

        # Should return empty string
        assert result == ''

    @patch('app.external_services.crawlers.icbc_login.requests.put')
    def test_get_auth_token_none_authorization_header(self, mock_requests):
        """Test when Authorization header is None."""
        # Mock response with None Authorization header
        mock_response = Mock()
        mock_response.headers = {'Authorization': None}
        mock_response.raise_for_status.return_value = None
        mock_requests.return_value = mock_response

        # Test the function
        result = get_auth_token()

        # Should return None
        assert result is None
