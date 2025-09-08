import pytest
from unittest.mock import patch, MagicMock, Mock
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models import Center
from app.external_services.crawlers.icbc_centers_crawler import ICBCCentersCrawler


class TestICBCCentersCrawler:
    """Test the ICBC centers crawler functionality."""
    
    def test_center_model_fields(self, db: Session):
        """Test that Center model has all required fields."""
        center = Center(
            pos_id=1234,
            name="Test Center",
            address="123 Test Street",
            city="Test City",
            postal_code="T1T 1T1",
            lng=-123000000,
            lat=49000000,
            url="https://test.com"
        )
        db.add(center)
        db.commit()
        db.refresh(center)
        
        # Verify all fields are set correctly
        assert center.id is not None
        assert center.pos_id == 1234
        assert center.name == "Test Center"
        assert center.address == "123 Test Street"
        assert center.city == "Test City"
        assert center.postal_code == "T1T 1T1"
        assert center.lng == -123000000
        assert center.lat == 49000000
        assert center.url == "https://test.com"
    
    def test_update_or_create_new_center(self, db: Session):
        """Test creating a new center via update_or_create method."""
        crawler = ICBCCentersCrawler()
        
        # Sample center data from ICBC API
        center_data = {
            'pos': {
                'posId': 1001,
                'agency': 'Vancouver Test Center',
                'address': '123 Main Street',
                'city': 'Vancouver',
                'postcode': 'V6B 1A1',
                'lng': -123.1,
                'lat': 49.2,
                'url': 'https://test.com'
            }
        }
        
        # Ensure no center with this pos_id exists
        existing = db.query(Center).filter(Center.pos_id == 1001).first()
        assert existing is None
        
        # Test creating new center
        crawler.update_or_create(db, center_data)
        
        # Verify center was created
        created_center = db.query(Center).filter(Center.pos_id == 1001).first()
        assert created_center is not None
        assert created_center.name == 'Vancouver Test Center'
        assert created_center.city == 'Vancouver'
        assert created_center.address == '123 Main Street'
        assert created_center.postal_code == 'V6B 1A1'
        assert created_center.lng == -123.1
        assert created_center.lat == 49.2
        assert created_center.url == 'https://test.com'
    
    def test_update_or_create_existing_center(self, db: Session):
        """Test updating an existing center via update_or_create method."""
        crawler = ICBCCentersCrawler()
        
        # Create an existing center first
        existing_center = Center(
            pos_id=1002,
            name="Old Center Name",
            address="Old Address",
            city="Old City",
            postal_code="O1D 1D1",
            lng=-122.0,
            lat=48.0,
            url="https://old.com"
        )
        db.add(existing_center)
        db.commit()
        
        # Updated center data
        updated_center_data = {
            'pos': {
                'posId': 1002,
                'agency': 'Updated Center Name',
                'address': 'Updated Address',
                'city': 'Updated City',
                'postcode': 'U1D 1D1',
                'lng': -123.0,
                'lat': 49.0,
                'url': 'https://updated.com'
            }
        }
        
        # Test updating existing center
        crawler.update_or_create(db, updated_center_data)
        
        # Verify center was updated
        updated_center = db.query(Center).filter(Center.pos_id == 1002).first()
        assert updated_center is not None
        assert updated_center.name == 'Updated Center Name'
        assert updated_center.city == 'Updated City'
        assert updated_center.address == 'Updated Address'
        assert updated_center.postal_code == 'U1D 1D1'
        assert updated_center.lng == -123.0
        assert updated_center.lat == 49.0
        assert updated_center.url == 'https://updated.com'
    
    @patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token')
    @patch('app.external_services.crawlers.icbc_centers_crawler.requests.put')
    def test_scrape_icbc_locations_success(self, mock_requests, mock_auth_token, db: Session):
        """Test successful scraping of ICBC locations."""
        crawler = ICBCCentersCrawler()
        
        # Mock auth token
        mock_auth_token.return_value = "fake_auth_token"
        
        # Mock API response
        mock_response = Mock()
        mock_response.json.return_value = [
            {
                'pos': {
                    'posId': 2001,
                    'agency': 'Mock Vancouver Center',
                    'address': '456 Mock Street',
                    'city': 'Vancouver',
                    'postcode': 'V6B 2B2',
                    'lng': -123.2,
                    'lat': 49.3,
                    'url': 'https://mock.com'
                }
            }
        ]
        mock_response.raise_for_status.return_value = None
        mock_requests.return_value = mock_response
        
        # Test scraping
        results = crawler.scrape_icbc_locations()
        
        # Verify results
        assert len(results) > 0
        assert results[0]['pos']['posId'] == 2001
        assert results[0]['pos']['agency'] == 'Mock Vancouver Center'
        assert results[0]['pos']['city'] == 'Vancouver'
        
        # Verify API was called
        mock_requests.assert_called()
        mock_auth_token.assert_called()
    
    @patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token')
    def test_scrape_icbc_locations_no_auth_token(self, mock_auth_token):
        """Test scraping when auth token is not available."""
        crawler = ICBCCentersCrawler()
        
        # Mock no auth token
        mock_auth_token.return_value = None
        
        # Test scraping
        results = crawler.scrape_icbc_locations()
        
        # Verify empty results
        assert results == []
    
    @patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token')
    @patch('app.external_services.crawlers.icbc_centers_crawler.requests.put')
    def test_scrape_icbc_locations_api_error(self, mock_requests, mock_auth_token):
        """Test scraping when API returns an error."""
        crawler = ICBCCentersCrawler()
        
        # Mock auth token
        mock_auth_token.return_value = "fake_auth_token"
        
        # Mock API error
        mock_requests.side_effect = Exception("API Error")
        
        # Test scraping
        results = crawler.scrape_icbc_locations()
        
        # Verify empty results due to error
        assert results == []
    
    @patch('app.external_services.crawlers.icbc_centers_crawler.get_auth_token')
    @patch('app.external_services.crawlers.icbc_centers_crawler.requests.put')
    @patch('app.external_services.crawlers.icbc_centers_crawler.db_session_as_context')
    def test_crawler_run_integration(self, mock_db_session, mock_requests, mock_auth_token, db: Session):
        """Test the full crawler run method with mocked API."""
        crawler = ICBCCentersCrawler()
        
        # Mock the database session to use the test database
        mock_db_session.return_value.__enter__.return_value = db
        mock_db_session.return_value.__exit__.return_value = None
        
        # Mock auth token
        mock_auth_token.return_value = "fake_auth_token"
        
        # Mock API response - return one center for the first request, empty for others
        call_count = 0
        def mock_response_side_effect(*args, **kwargs):
            nonlocal call_count
            mock_response = Mock()
            call_count += 1
            
            # Return center data for the first call only
            if call_count == 1:
                mock_response.json.return_value = [
                    {
                        'pos': {
                            'posId': 3001,
                            'agency': 'Integration Test Center',
                            'address': '789 Integration Ave',
                            'city': 'Victoria',
                            'postcode': 'V8W 3C3',
                            'lng': -123.4,
                            'lat': 48.4,
                            'url': 'https://integration.com'
                        }
                    }
                ]
            else:
                mock_response.json.return_value = []
            mock_response.raise_for_status.return_value = None
            return mock_response
        
        mock_requests.side_effect = mock_response_side_effect
        
        # Ensure no center exists initially
        initial_count = db.query(func.count(Center.id)).scalar()
        
        # Run the crawler
        crawler.run()
        
        # Verify center was added to database
        final_count = db.query(func.count(Center.id)).scalar()
        assert final_count == initial_count + 1
        
        # Verify the specific center
        center = db.query(Center).filter(Center.pos_id == 3001).first()
        assert center is not None
        assert center.name == 'Integration Test Center'
        assert center.city == 'Victoria'
        assert center.address == '789 Integration Ave'
    
    def test_verify_real_centers_in_database(self, db: Session):
        """Test to verify that real centers exist in the database from actual crawling."""
        # This test will pass if centers were actually crawled and stored
        center_count = db.query(func.count(Center.id)).scalar()
        
        if center_count > 0:
            # Verify we have centers with real ICBC data
            vancouver_centers = db.query(Center).filter(Center.city == 'Vancouver').all()
            victoria_centers = db.query(Center).filter(Center.city == 'Victoria').all()
            
            assert len(vancouver_centers) > 0, "Should have Vancouver centers"
            assert len(victoria_centers) > 0, "Should have Victoria centers"
            
            # Verify center has all required fields
            first_center = db.query(Center).first()
            assert first_center.pos_id is not None
            assert first_center.name is not None
            assert first_center.address is not None
            assert first_center.city is not None
            assert first_center.postal_code is not None
            assert first_center.lng is not None
            assert first_center.lat is not None
            assert first_center.url is not None
            
            # Verify data quality
            centers_with_missing_data = db.query(Center).filter(
                (Center.name.is_(None)) | 
                (Center.address.is_(None)) | 
                (Center.city.is_(None)) |
                (Center.postal_code.is_(None))
            ).count()
            
            assert centers_with_missing_data == 0, "All centers should have complete data"
            
            print(f"✅ Found {center_count} centers in database")
            print(f"✅ Vancouver centers: {len(vancouver_centers)}")
            print(f"✅ Victoria centers: {len(victoria_centers)}")
            print(f"✅ Sample center: {first_center.name} in {first_center.city}")
            
            # Show centers by city
            cities = db.query(Center.city, func.count(Center.id)).group_by(Center.city).order_by(func.count(Center.id).desc()).limit(5).all()
            print(f"✅ Top cities: {dict(cities)}")
        else:
            pytest.skip("No centers found in database - run crawler first")
