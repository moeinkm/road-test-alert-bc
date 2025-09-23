import pytest
from unittest.mock import Mock, patch, MagicMock
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import smtplib

from app.external_services.email_service import SMTPGmailService


class TestSMTPGmailService:
    """Test cases for SMTP Gmail Service."""

    def setup_method(self):
        """Set up test fixtures."""
        self.app_password = "test_app_password"
        self.sender_email = "test@example.com"
        self.to_emails = "recipient1@example.com, recipient2@example.com"

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_init_establishes_smtp_connection(self, mock_smtp):
        """Test that initialization establishes proper SMTP connection."""
        # Arrange
        mock_server = Mock()
        mock_smtp.return_value = mock_server

        # Act
        service = SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

        # Assert - Focus on behavior, not specific values
        assert service.sender_email == self.sender_email
        assert service.to_emails == self.to_emails
        assert service.server == mock_server
        
        # Verify SMTP connection process
        mock_smtp.assert_called_once()
        mock_server.starttls.assert_called_once()
        mock_server.login.assert_called_once()
        
        # Verify login was called with correct credentials
        login_args = mock_server.login.call_args[0]
        assert login_args[0] == self.sender_email
        assert login_args[1] == self.app_password

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_init_handles_connection_errors(self, mock_smtp):
        """Test that initialization properly handles SMTP connection errors."""
        # Arrange
        mock_smtp.side_effect = smtplib.SMTPConnectError(421, "Connection failed")

        # Act & Assert - Focus on behavior: connection errors should be raised
        with pytest.raises(smtplib.SMTPConnectError):
            SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_init_login_error(self, mock_smtp):
        """Test initialization when login fails."""
        # Mock SMTP server
        mock_server = Mock()
        mock_server.starttls.return_value = None
        mock_server.login.side_effect = smtplib.SMTPAuthenticationError(535, "Authentication failed")
        mock_smtp.return_value = mock_server

        # Test initialization
        with pytest.raises(smtplib.SMTPAuthenticationError):
            SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_create_message_html(self, mock_smtp):
        """Test creating HTML email message."""
        # Mock SMTP server
        mock_server = Mock()
        mock_smtp.return_value = mock_server

        # Initialize service
        service = SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

        # Test data
        subject = "Test Subject"
        message = "<h1>Test HTML Message</h1>"
        from_header = "Test Sender <"

        # Test the method
        result = service.create_message(subject, message, from_header, 'html')

        # Assertions
        assert isinstance(result, MIMEMultipart)
        assert result['Subject'] == subject
        assert result['From'] == f'{from_header}{self.sender_email}'
        assert result['To'] == self.to_emails

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_create_message_plain_text(self, mock_smtp):
        """Test creating plain text email message."""
        # Mock SMTP server
        mock_server = Mock()
        mock_smtp.return_value = mock_server

        # Initialize service
        service = SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

        # Test data
        subject = "Test Subject"
        message = "Test plain text message"
        from_header = "Test Sender <"

        # Test the method
        result = service.create_message(subject, message, from_header, 'plain')

        # Assertions
        assert isinstance(result, MIMEMultipart)
        assert result['Subject'] == subject
        assert result['From'] == f'{from_header}{self.sender_email}'
        assert result['To'] == self.to_emails

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_create_message_without_from_header(self, mock_smtp):
        """Test creating message without from_header."""
        # Mock SMTP server
        mock_server = Mock()
        mock_smtp.return_value = mock_server

        # Initialize service
        service = SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

        # Test data
        subject = "Test Subject"
        message = "Test message"
        from_header = ""

        # Test the method
        result = service.create_message(subject, message, from_header)

        # Assertions
        assert result['From'] == self.sender_email

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_send_message_success(self, mock_smtp):
        """Test successful message sending."""
        # Mock SMTP server
        mock_server = Mock()
        mock_smtp.return_value = mock_server

        # Initialize service
        service = SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

        # Create test message
        message = MIMEMultipart()
        message['Subject'] = "Test"
        message['From'] = self.sender_email
        message['To'] = self.to_emails

        # Test the method
        service.send_message(message)

        # Assertions
        mock_server.sendmail.assert_called_once_with(
            self.sender_email,
            self.to_emails.split(', '),
            message.as_string()
        )

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_send_message_failure(self, mock_smtp):
        """Test message sending failure."""
        # Mock SMTP server
        mock_server = Mock()
        mock_server.sendmail.side_effect = smtplib.SMTPException("Send failed")
        mock_smtp.return_value = mock_server

        # Initialize service
        service = SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

        # Create test message
        message = MIMEMultipart()
        message['Subject'] = "Test"
        message['From'] = self.sender_email
        message['To'] = self.to_emails

        # Test the method
        with pytest.raises(smtplib.SMTPException):
            service.send_message(message)

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_send_message_recipient_error(self, mock_smtp):
        """Test message sending with recipient error."""
        # Mock SMTP server
        mock_server = Mock()
        mock_server.sendmail.side_effect = smtplib.SMTPRecipientsRefused("Recipients refused")
        mock_smtp.return_value = mock_server

        # Initialize service
        service = SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

        # Create test message
        message = MIMEMultipart()
        message['Subject'] = "Test"
        message['From'] = self.sender_email
        message['To'] = self.to_emails

        # Test the method
        with pytest.raises(smtplib.SMTPRecipientsRefused):
            service.send_message(message)

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_send_message_data_error(self, mock_smtp):
        """Test message sending with data error."""
        # Mock SMTP server
        mock_server = Mock()
        mock_server.sendmail.side_effect = smtplib.SMTPDataError(550, "Data error")
        mock_smtp.return_value = mock_server

        # Initialize service
        service = SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

        # Create test message
        message = MIMEMultipart()
        message['Subject'] = "Test"
        message['From'] = self.sender_email
        message['To'] = self.to_emails

        # Test the method
        with pytest.raises(smtplib.SMTPDataError):
            service.send_message(message)

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_close_connection_success(self, mock_smtp):
        """Test successful connection closure."""
        # Mock SMTP server
        mock_server = Mock()
        mock_smtp.return_value = mock_server

        # Initialize service
        service = SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

        # Test the method
        service.close_connection()

        # Assertions
        mock_server.quit.assert_called_once()

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_close_connection_error(self, mock_smtp):
        """Test connection closure with error."""
        # Mock SMTP server
        mock_server = Mock()
        mock_server.quit.side_effect = smtplib.SMTPException("Quit failed")
        mock_smtp.return_value = mock_server

        # Initialize service
        service = SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

        # Test the method
        with pytest.raises(smtplib.SMTPException):
            service.close_connection()

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_send_message_with_single_recipient(self, mock_smtp):
        """Test sending message to single recipient."""
        # Mock SMTP server
        mock_server = Mock()
        mock_smtp.return_value = mock_server

        # Initialize service with single recipient
        single_recipient = "single@example.com"
        service = SMTPGmailService(self.app_password, self.sender_email, single_recipient)

        # Create test message
        message = MIMEMultipart()
        message['Subject'] = "Test"
        message['From'] = self.sender_email
        message['To'] = single_recipient

        # Test the method
        service.send_message(message)

        # Assertions
        mock_server.sendmail.assert_called_once_with(
            self.sender_email,
            [single_recipient],  # Should be a list with single item
            message.as_string()
        )

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_send_message_with_multiple_recipients(self, mock_smtp):
        """Test sending message to multiple recipients."""
        # Mock SMTP server
        mock_server = Mock()
        mock_smtp.return_value = mock_server

        # Initialize service with multiple recipients
        multiple_recipients = "user1@example.com, user2@example.com, user3@example.com"
        service = SMTPGmailService(self.app_password, self.sender_email, multiple_recipients)

        # Create test message
        message = MIMEMultipart()
        message['Subject'] = "Test"
        message['From'] = self.sender_email
        message['To'] = multiple_recipients

        # Test the method
        service.send_message(message)

        # Assertions
        expected_recipients = multiple_recipients.split(', ')
        mock_server.sendmail.assert_called_once_with(
            self.sender_email,
            expected_recipients,
            message.as_string()
        )

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_create_message_with_special_characters(self, mock_smtp):
        """Test creating message with special characters."""
        # Mock SMTP server
        mock_server = Mock()
        mock_smtp.return_value = mock_server

        # Initialize service
        service = SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

        # Test data with special characters
        subject = "Test Subject with émojis 🚀 and special chars: @#$%"
        message = "<h1>Test with émojis 🚀 and special chars: @#$%</h1>"
        from_header = "Test Sender <"

        # Test the method
        result = service.create_message(subject, message, from_header)

        # Assertions
        assert result['Subject'] == subject
        assert result['From'] == f'{from_header}{self.sender_email}'

    @patch('app.external_services.email_service.smtplib.SMTP')
    def test_create_message_with_long_content(self, mock_smtp):
        """Test creating message with long content."""
        # Mock SMTP server
        mock_server = Mock()
        mock_smtp.return_value = mock_server

        # Initialize service
        service = SMTPGmailService(self.app_password, self.sender_email, self.to_emails)

        # Test data with long content
        subject = "Test Subject"
        message = "A" * 10000  # Very long message
        from_header = "Test Sender <"

        # Test the method
        result = service.create_message(subject, message, from_header)

        # Assertions
        assert result['Subject'] == subject
        assert result['From'] == f'{from_header}{self.sender_email}'
