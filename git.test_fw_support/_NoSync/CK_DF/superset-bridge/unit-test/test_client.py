#!/usr/bin/env python3
"""
Test client for Superset Bridge Proxy

This script tests the proxy by connecting using the expected Aurora parameters
and executing sample queries to verify the MCP bridge is working correctly.
"""

import psycopg2
import os
import sys
import time
import logging
from typing import List, Dict, Any

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class ProxyTestClient:
    """Test client for the Superset Bridge Proxy"""

    def __init__(self):
        # Use the expected Aurora connection parameters
        self.connection_params = {
            'host': os.environ.get('AURORA_ENDPOINT', 'localhost'),
            'port': int(os.environ.get('AURORA_PORT', '3306')),
            'user': 'postgres',
            'password': os.environ.get('AURORA_PASSWORD', 'DEFAULT_PASSWORD'),
            'database': 'postgres',
            
        }
        self.connection = None

    def connect(self) -> bool:
        """Connect to the proxy"""
        try:
            logger.info(f"Connecting to proxy at {self.connection_params['host']}:{self.connection_params['port']}")
            self.connection = psycopg2.connect(**self.connection_params)
            logger.info("Successfully connected to proxy")
            return True

        except psycopg2.OperationalError as e:
            logger.error(f"Connection failed: {e}")
            logger.error("Make sure the proxy is running: ./superset-bridge status")
            return False
        except Exception as e:
            logger.error(f"Unexpected connection error: {e}")
            return False

    def disconnect(self):
        """Disconnect from proxy"""
        if self.connection:
            self.connection.close()
            self.connection = None
            logger.info("Disconnected from proxy")

    def execute_query(self, sql: str, description: str = "") -> bool:
        """Execute a test query and display results"""
        if not self.connection:
            logger.error("Not connected to proxy")
            return False

        try:
            logger.info(f"Executing {description or 'query'}: {sql}")

            cursor = self.connection.cursor()
            start_time = time.time()
            cursor.execute(sql)
            execution_time = time.time() - start_time

            # Handle different query types
            if sql.strip().lower().startswith('select'):
                results = cursor.fetchall()
                column_names = [desc[0] for desc in cursor.description] if cursor.description else []

                logger.info(f"Query completed in {execution_time:.3f}s, {len(results)} rows returned")

                if results:
                    logger.info("Results:")
                    if column_names:
                        logger.info(f"Columns: {', '.join(column_names)}")

                    for i, row in enumerate(results[:5]):  # Show first 5 rows
                        logger.info(f"Row {i+1}: {row}")

                    if len(results) > 5:
                        logger.info(f"... and {len(results) - 5} more rows")
                else:
                    logger.info("No results returned")

            else:
                # Non-SELECT queries
                self.connection.commit()
                logger.info(f"Query completed in {execution_time:.3f}s")

            cursor.close()
            return True

        except psycopg2.Error as e:
            logger.error(f"Database error: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            return False

    def run_test_suite(self):
        """Run a comprehensive test suite"""
        if not self.connect():
            return False

        test_queries = [
            ("SELECT version()", "PostgreSQL version check"),
            ("SELECT current_database()", "Current database check"),
            ("SELECT current_user", "Current user check"),
            ("SELECT current_timestamp", "Timestamp check"),
            ("SELECT 1 + 1 as result", "Basic arithmetic"),
            ("SELECT 'Hello from proxy!' as message", "String literal"),
            ("SHOW server_version", "Show server version"),
        ]

        # Database exploration queries (these will likely work via MCP)
        exploration_queries = [
            ("SELECT schemaname FROM pg_catalog.pg_tables WHERE schemaname NOT IN ('information_schema', 'pg_catalog') GROUP BY schemaname LIMIT 5", "List schemas"),
            ("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public' LIMIT 10", "List public tables"),
            ("SELECT table_name, column_name, data_type FROM information_schema.columns WHERE table_schema = 'public' LIMIT 10", "Column information"),
        ]

        passed = 0
        total = len(test_queries) + len(exploration_queries)

        logger.info("=" * 60)
        logger.info("RUNNING BASIC TEST SUITE")
        logger.info("=" * 60)

        # Run basic tests
        for sql, description in test_queries:
            if self.execute_query(sql, description):
                passed += 1
            print()  # Empty line for readability

        logger.info("=" * 60)
        logger.info("RUNNING DATABASE EXPLORATION TESTS")
        logger.info("=" * 60)

        # Run exploration tests
        for sql, description in exploration_queries:
            if self.execute_query(sql, description):
                passed += 1
            print()

        logger.info("=" * 60)
        logger.info(f"TEST RESULTS: {passed}/{total} tests passed")
        logger.info("=" * 60)

        self.disconnect()
        return passed == total

    def interactive_mode(self):
        """Interactive query mode for manual testing"""
        if not self.connect():
            return

        logger.info("Entering interactive mode. Type 'quit' or 'exit' to stop.")
        logger.info("Enter SQL queries to execute them against the proxy.")

        while True:
            try:
                query = input("\nSQL> ").strip()

                if query.lower() in ['quit', 'exit', 'q']:
                    break

                if not query:
                    continue

                self.execute_query(query, "Interactive query")

            except KeyboardInterrupt:
                print("\nGoodbye!")
                break
            except EOFError:
                print("\nGoodbye!")
                break

        self.disconnect()


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="Test client for Superset Bridge Proxy")
    parser.add_argument('--interactive', '-i', action='store_true',
                       help='Run in interactive mode')
    parser.add_argument('--query', '-q', type=str,
                       help='Execute a single query and exit')
    parser.add_argument('--host', default=None,
                       help='Override proxy host')
    parser.add_argument('--port', type=int, default=None,
                       help='Override proxy port')
    parser.add_argument('--password', default=None,
                       help='Override password')

    args = parser.parse_args()

    client = ProxyTestClient()

    # Override connection parameters if provided
    if args.host:
        client.connection_params['host'] = args.host
    if args.port:
        client.connection_params['port'] = args.port
    if args.password:
        client.connection_params['password'] = args.password

    logger.info(f"Using connection parameters: {client.connection_params}")

    if args.query:
        # Single query mode
        if client.connect():
            client.execute_query(args.query, "Single query")
            client.disconnect()
    elif args.interactive:
        # Interactive mode
        client.interactive_mode()
    else:
        # Test suite mode (default)
        success = client.run_test_suite()
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
