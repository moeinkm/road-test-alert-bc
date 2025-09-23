import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
import requests

from app.external_services.crawlers.icbc_centers_crawler import ICBCCentersCrawler
from app.models import Center


class TestICBCCentersCrawler:
    """Test cases for ICBC Centers Crawler."""

    def setup_method(self):
        """Set up test fixtures."""
        self.crawler = ICBCCentersCrawler()
        # Use more realistic test data that represents actual ICBC response structure
        self.sample_center_data = {
            'pos': {
                'posId': '12345',
                'agency': 'ICBC Test Center',
                'address': '123 Main Street',
                'city': 'Vancouver',
                'postcode': 'V6B 1A1',
                'lng': -123.13377,
                'lat': 49.283037,
                'url': 'https://onlinebusiness.icbc.com/webdeas-ui/booking'
            }
        }
        
        # Create a minimal test location for controlled testing
        self.test_location = {'city': 'Vancouver', "lng": -123.13377, "lat": 49.283037}

    @patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token')
    @patch('app.external_services.crawlers.icbc_centers_crawler.requests.put')
    @patch('app.external_services.crawlers.icbc_centers_crawler.constants.TEST_LOCATIONS_TO_SCRAPE', [{'city': 'Vancouver', "lng":-123.13377, "lat":49.283037}])
    def test_scrape_icbc_locations_success(self, mock_requests, mock_get_auth_token):
        """Test successful scraping returns valid center data."""
        # Arrange
        mock_get_auth_token.return_value = "Bearer test_token"
        mock_response = Mock()
        mock_response.json.return_value = [self.sample_center_data]
        mock_response.raise_for_status.return_value = None
        mock_requests.return_value = mock_response

        # Act
        result = self.crawler.scrape_icbc_locations()

        # Assert - Focus on behavior, not implementation details
        assert isinstance(result, list)
        assert len(result) > 0
        assert all('pos' in item for item in result)  # All items should have pos data
        assert all('posId' in item['pos'] for item in result)  # All should have posId
        
        # Verify authentication was attempted
        mock_get_auth_token.assert_called_once()
        
        # Verify HTTP request was made (but don't assert exact call count)
        assert mock_requests.called

    @patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token')
    def test_scrape_icbc_locations_no_auth_token(self, mock_get_auth_token):
        """Test scraping returns empty list when authentication fails."""
        # Arrange
        mock_get_auth_token.return_value = None

        # Act
        result = self.crawler.scrape_icbc_locations()

        # Assert - Focus on the behavior: no auth = no data
        assert result == []
        mock_get_auth_token.assert_called_once()

    @patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token')
    @patch('app.external_services.crawlers.icbc_centers_crawler.requests.put')
    @patch('app.external_services.crawlers.icbc_centers_crawler.constants.TEST_LOCATIONS_TO_SCRAPE', [{'city': 'Vancouver', "lng":-123.13377, "lat":49.283037}])
    def test_scrape_icbc_locations_handles_network_errors(self, mock_requests, mock_get_auth_token):
        """Test scraping gracefully handles network errors."""
        # Arrange
        mock_get_auth_token.return_value = "Bearer test_token"
        mock_requests.side_effect = requests.RequestException("Network error")

        # Act
        result = self.crawler.scrape_icbc_locations()

        # Assert - Focus on behavior: network errors should not crash the method
        assert result == []
        mock_get_auth_token.assert_called_once()

    @patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token')
    @patch('app.external_services.crawlers.icbc_centers_crawler.requests.put')
    @patch('app.external_services.crawlers.icbc_centers_crawler.constants.TEST_LOCATIONS_TO_SCRAPE', [{'city': 'Vancouver', "lng":-123.13377, "lat":49.283037}])
    def test_scrape_icbc_locations_http_error(self, mock_requests, mock_get_auth_token):
        """Test scraping when HTTP error occurs."""
        
        # Mock authentication
        mock_get_auth_token.return_value = "Bearer test_token"
        
        # Mock HTTP error
        mock_response = Mock()
        mock_response.raise_for_status.side_effect = requests.HTTPError("404 Not Found")
        mock_requests.return_value = mock_response

        # Test the method
        result = self.crawler.scrape_icbc_locations()

        # Assertions
        assert result == []
        mock_get_auth_token.assert_called_once()

    @patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token')
    @patch('app.external_services.crawlers.icbc_centers_crawler.requests.put')
    @patch('app.external_services.crawlers.icbc_centers_crawler.constants.TEST_LOCATIONS_TO_SCRAPE', [{'city': 'Vancouver', "lng":-123.13377, "lat":49.283037}])
    def test_scrape_icbc_locations_non_list_response(self, mock_requests, mock_get_auth_token):
        """Test scraping when response is not a list."""
        
        # Mock authentication
        mock_get_auth_token.return_value = "Bearer test_token"
        
        # Mock non-list response
        mock_response = Mock()
        mock_response.json.return_value = self.sample_center_data  # Single dict, not list
        mock_response.raise_for_status.return_value = None
        mock_requests.return_value = mock_response

        # Test the method
        result = self.crawler.scrape_icbc_locations()

        # Assertions
        assert len(result) == 1
        assert result[0] == self.sample_center_data

    def test_update_or_create_creates_new_center_when_not_exists(self):
        """Test that new centers are created when they don't exist in database."""
        # Arrange
        mock_db = Mock()
        mock_db.query.return_value.filter.return_value.first.return_value = None  # No existing center

        # Act
        self.crawler.update_or_create(mock_db, self.sample_center_data)

        # Assert - Focus on behavior: new center should be added and committed
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        
        # Verify the added object is a Center instance
        added_center = mock_db.add.call_args[0][0]
        assert isinstance(added_center, Center)
        assert added_center.pos_id == self.sample_center_data['pos']['posId']

    def test_update_or_create_updates_existing_center(self):
        """Test that existing centers are updated rather than creating duplicates."""
        # Arrange
        existing_center = Mock()
        existing_center.pos_id = '12345'
        mock_db = Mock()
        mock_db.query.return_value.filter.return_value.first.return_value = existing_center

        # Act
        self.crawler.update_or_create(mock_db, self.sample_center_data)

        # Assert - Focus on behavior: existing center should be updated, not duplicated
        mock_db.add.assert_not_called()  # Should not add new center
        mock_db.commit.assert_called_once()
        
        # Verify the existing center was updated with new data
        assert existing_center.name == self.sample_center_data['pos']['agency']
        assert existing_center.address == self.sample_center_data['pos']['address']

    def test_update_or_create_handles_database_errors_gracefully(self):
        """Test that database errors are handled gracefully with rollback."""
        # Arrange
        mock_db = Mock()
        mock_db.query.return_value.filter.return_value.first.return_value = None
        mock_db.commit.side_effect = Exception("Database error")

        # Act
        self.crawler.update_or_create(mock_db, self.sample_center_data)

        # Assert - Focus on behavior: errors should trigger rollback
        mock_db.rollback.assert_called_once()

    def test_update_or_create_handles_incomplete_data_gracefully(self):
        """Test that incomplete data is handled gracefully without crashing."""
        # Arrange
        mock_db = Mock()
        mock_db.query.return_value.filter.return_value.first.return_value = None
        incomplete_data = {'pos': {'posId': '12345'}}  # Missing required fields

        # Act
        self.crawler.update_or_create(mock_db, incomplete_data)

        # Assert - Focus on behavior: incomplete data should not crash, should rollback
        mock_db.add.assert_not_called()
        mock_db.rollback.assert_called_once()

    @patch('app.external_services.crawlers.icbc_centers_crawler.db_session_as_context')
    def test_run_success(self, mock_db_context):
        """Test successful run of the crawler."""
        # Mock scraping data
        with patch.object(self.crawler, 'scrape_icbc_locations') as mock_scrape:
            mock_scrape.return_value = [self.sample_center_data]
            
            # Mock database context
            mock_db = Mock()
            mock_db_context.return_value.__enter__.return_value = mock_db
            mock_db_context.return_value.__exit__.return_value = None

            # Test the method
            self.crawler.run()

            # Assertions
            mock_scrape.assert_called_once()
            mock_db_context.assert_called_once()

    def test_run_no_data(self):
        """Test run when no data is returned from scraping."""
        # Mock no data
        with patch.object(self.crawler, 'scrape_icbc_locations') as mock_scrape:
            mock_scrape.return_value = []

            # Test the method
            self.crawler.run()

            # Assertions
            mock_scrape.assert_called_once()

    def test_run_scrape_exception(self):
        """Test run when scraping raises an exception."""
        # Mock scraping exception
        with patch.object(self.crawler, 'scrape_icbc_locations') as mock_scrape:
            mock_scrape.side_effect = Exception("Scraping failed")

            # Test the method
            self.crawler.run()

            # Assertions
            mock_scrape.assert_called_once()

    @patch('app.external_services.crawlers.icbc_centers_crawler.db_session_as_context')
    def test_run_center_update_exception(self, mock_db_context):
        """Test run when center update raises an exception."""
        # Mock scraping data
        with patch.object(self.crawler, 'scrape_icbc_locations') as mock_scrape:
            mock_scrape.return_value = [self.sample_center_data]
            
            # Mock database context with error
            mock_db = Mock()
            mock_db_context.return_value.__enter__.return_value = mock_db
            mock_db_context.return_value.__exit__.return_value = None
            
            # Mock center update exception
            mock_db.query.return_value.filter.return_value.first.side_effect = Exception("DB error")

            # Test the method
            self.crawler.run()

            # Assertions
            mock_scrape.assert_called_once()
            mock_db_context.assert_called_once()

    @patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token')
    @patch('app.external_services.crawlers.icbc_centers_crawler.requests.put')
    @patch('app.external_services.crawlers.icbc_centers_crawler.constants.TEST_LOCATIONS_TO_SCRAPE', [
        {'city': 'Vancouver', "lng":-123.13377, "lat":49.283037},
        {'city': 'Abbotsford', "lng":-122.30377, "lat":49.063037}
    ])
    def test_scrape_icbc_locations_multiple_locations(self, mock_requests, mock_get_auth_token):
        """Test scraping multiple locations."""
        
        # Mock authentication
        mock_get_auth_token.return_value = "Bearer test_token"
        
        # Mock responses for multiple locations
        mock_responses = [
            Mock(json=Mock(return_value=[self.sample_center_data]), raise_for_status=Mock()),
            Mock(json=Mock(return_value=[{**self.sample_center_data, 'pos': {**self.sample_center_data['pos'], 'posId': '67890'}}]), raise_for_status=Mock())
        ]
        mock_requests.side_effect = mock_responses

        # Test the method
        result = self.crawler.scrape_icbc_locations()

        # Assertions - should have 2 results (one for each location)
        assert len(result) == 2
        assert result[0]['pos']['posId'] == '12345'
        assert result[1]['pos']['posId'] == '67890'

    @patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token')
    @patch('app.external_services.crawlers.icbc_centers_crawler.requests.put')
    @patch('app.external_services.crawlers.icbc_centers_crawler.constants.TEST_LOCATIONS_TO_SCRAPE', [{'city': 'Vancouver', "lng":-123.13377, "lat":49.283037}])
    def test_scrape_icbc_locations_timeout(self, mock_requests, mock_get_auth_token):
        """Test scraping with timeout."""
        
        # Mock authentication
        mock_get_auth_token.return_value = "Bearer test_token"
        
        # Mock timeout exception
        mock_requests.side_effect = requests.Timeout("Request timeout")

        # Test the method
        result = self.crawler.scrape_icbc_locations()

        # Assertions
        assert result == []
        mock_get_auth_token.assert_called_once()

    def test_update_or_create_handles_none_values_appropriately(self):
        """Test that None values in data are handled appropriately."""
        # Arrange
        mock_db = Mock()
        mock_db.query.return_value.filter.return_value.first.return_value = None
        center_data_with_none = {
            'pos': {
                'posId': '12345',
                'agency': None,
                'address': '123 Main St',
                'city': 'Vancouver',
                'postcode': None,
                'lng': -123.13377,
                'lat': 49.283037,
                'url': 'https://onlinebusiness.icbc.com/webdeas-ui/booking'
            }
        }

        # Act
        self.crawler.update_or_create(mock_db, center_data_with_none)

        # Assert - Focus on behavior: should handle None values without crashing
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        
        # Verify the center was created with the provided data (including None values)
        added_center = mock_db.add.call_args[0][0]
        assert added_center.pos_id == '12345'
        assert added_center.name is None  # None value should be preserved
        assert added_center.address == '123 Main St'

    # Integration-style tests that focus on overall behavior
    def test_scrape_icbc_locations_returns_structured_data(self):
        """Test that scraping returns properly structured data regardless of response format."""
        with patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token') as mock_auth, \
             patch('app.external_services.crawlers.icbc_centers_crawler.requests.put') as mock_requests, \
             patch('app.external_services.crawlers.icbc_centers_crawler.constants.TEST_LOCATIONS_TO_SCRAPE', [self.test_location]):
            
            # Arrange
            mock_auth.return_value = "Bearer test_token"
            mock_response = Mock()
            mock_response.json.return_value = [self.sample_center_data]
            mock_response.raise_for_status.return_value = None
            mock_requests.return_value = mock_response

            # Act
            result = self.crawler.scrape_icbc_locations()

            # Assert - Focus on data structure, not implementation
            assert isinstance(result, list)
            assert len(result) > 0
            for item in result:
                assert isinstance(item, dict)
                assert 'pos' in item
                assert isinstance(item['pos'], dict)
                assert 'posId' in item['pos']

    def test_scrape_icbc_locations_handles_various_response_formats(self):
        """Test that scraping handles both list and single object responses."""
        with patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token') as mock_auth, \
             patch('app.external_services.crawlers.icbc_centers_crawler.requests.put') as mock_requests, \
             patch('app.external_services.crawlers.icbc_centers_crawler.constants.TEST_LOCATIONS_TO_SCRAPE', [self.test_location]):
            
            # Arrange - Test with single object response (not list)
            mock_auth.return_value = "Bearer test_token"
            mock_response = Mock()
            mock_response.json.return_value = self.sample_center_data  # Single object, not list
            mock_response.raise_for_status.return_value = None
            mock_requests.return_value = mock_response

            # Act
            result = self.crawler.scrape_icbc_locations()

            # Assert - Should still return a list
            assert isinstance(result, list)
            assert len(result) == 1
            assert result[0] == self.sample_center_data

    def test_crawler_run_handles_empty_data_gracefully(self):
        """Test that the crawler run method handles empty data without crashing."""
        with patch.object(self.crawler, 'scrape_icbc_locations') as mock_scrape:
            # Arrange
            mock_scrape.return_value = []  # No data returned

            # Act
            self.crawler.run()

            # Assert - Should not crash, should complete gracefully
            mock_scrape.assert_called_once()

    def test_crawler_run_handles_scraping_failures_gracefully(self):
        """Test that the crawler run method handles scraping failures without crashing."""
        with patch.object(self.crawler, 'scrape_icbc_locations') as mock_scrape:
            # Arrange
            mock_scrape.side_effect = Exception("Scraping failed")

            # Act
            self.crawler.run()

            # Assert - Should not crash, should handle exception gracefully
            mock_scrape.assert_called_once()
