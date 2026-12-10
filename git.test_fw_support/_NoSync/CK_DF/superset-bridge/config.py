"""Configuration management for Superset Bridge Proxy Agent"""
import os
import logging
from typing import Dict, Any


class Config:
    """Configuration class for the proxy agent"""

    def __init__(self):
        self.setup_logging()
        self.load_config()

    def load_config(self):
        """Load configuration from environment variables"""
        # Proxy server configuration
        self.PROXY_HOST = os.environ.get('PROXY_HOST', 'localhost')
        self.PROXY_PORT = int(os.environ.get('PROXY_PORT', '3306'))

        # Expected client credentials (what clients should use to connect)
        self.AURORA_USERNAME = 'postgres'
        self.AURORA_DBNAME = 'postgres'
        self.AURORA_PASSWORD = os.environ.get('AURORA_PASSWORD', 'DEFAULT_PASSWORD')
        self.AURORA_ENDPOINT = os.environ.get('AURORA_ENDPOINT', 'localhost')

        # MCP/Superset configuration (for actual backend connection)
        self.SUPERSET_URL_EVN = os.environ.get('SUPERSET_URL_EVN')
        self.SUPERSET_URL_EVT = os.environ.get('SUPERSET_URL_EVT')
        self.EVEQA_USER = os.environ.get('EVEQA_USER')
        self.EVEQA_PASSWORD = os.environ.get('EVEQA_PASSWORD')

        # Database ID for Aurora (can be set via environment or determined at runtime)
        self.SUPERSET_AURORA_DB_ID_EVN = os.environ.get('SUPERSET_AURORA_DB_ID_EVN', '200')
        self.AURORA_DATABASE_ID = None

        # Query limits and safety
        self.MAX_QUERY_LENGTH = int(os.environ.get('MAX_QUERY_LENGTH', '10000'))
        self.QUERY_TIMEOUT = int(os.environ.get('QUERY_TIMEOUT', '300'))  # 5 minutes
        self.MAX_ROWS = int(os.environ.get('MAX_ROWS', '1000'))

        # Retry configuration
        self.MAX_RETRIES = int(os.environ.get('MAX_RETRIES', '3'))
        self.RETRY_DELAY = float(os.environ.get('RETRY_DELAY', '1.0'))

        # Logging configuration
        self.LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
        self.LOG_QUERIES = os.environ.get('LOG_QUERIES', 'true').lower() == 'true'

    def setup_logging(self):
        """Setup logging configuration"""
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        logging.basicConfig(
            level=getattr(logging, os.environ.get('LOG_LEVEL', 'INFO')),
            format=log_format,
            handlers=[
                logging.StreamHandler(),
                logging.FileHandler('superset-bridge.log')
            ]
        )

    def get_connection_info(self) -> Dict[str, Any]:
        """Get connection information for logging"""
        return {
            'proxy_host': self.PROXY_HOST,
            'proxy_port': self.PROXY_PORT,
            'expected_username': self.AURORA_USERNAME,
            'expected_dbname': self.AURORA_DBNAME,
            'superset_configured': bool(self.SUPERSET_URL_EVN or self.SUPERSET_URL_EVT),
            'credentials_configured': bool(self.EVEQA_USER and self.EVEQA_PASSWORD)
        }

    def validate_config(self) -> bool:
        """Validate that required configuration is present"""
        missing = []

        if not (self.SUPERSET_URL_EVN or self.SUPERSET_URL_EVT):
            missing.append('SUPERSET_URL_EVN or SUPERSET_URL_EVT')

        if not self.EVEQA_USER:
            missing.append('EVEQA_USER')

        if not self.EVEQA_PASSWORD:
            missing.append('EVEQA_PASSWORD')

        if missing:
            logging.error(f"Missing required configuration: {', '.join(missing)}")
            return False

        return True


# Global configuration instance
config = Config()
