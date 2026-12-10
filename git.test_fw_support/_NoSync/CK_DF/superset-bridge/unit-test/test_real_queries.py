#!/usr/bin/env python3
"""
Real Database Query Test Script for Superset Bridge Proxy

This script tests the proxy using actual queries from the regression stats module
to validate connectivity to real Aurora database via MCP bridge.

Based on queries from: /workspace/test_tools/.tmp_exclude/reg-stat/cm-unzip/testset_reg_stats/test_reg_stats.py
"""

import psycopg2
import os
import sys
import time
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class RealQueryTester:
    """Test the proxy with real database queries from regression stats"""

    def __init__(self):
        # Use the same connection parameters as the original code
        self.connection_params = {
            'host': os.environ.get('AURORA_ENDPOINT', 'localhost'),
            'port': int(os.environ.get('AURORA_PORT', '3306')),
            'user': 'postgres',
            'password': os.environ.get('AURORA_PASSWORD', 'DEFAULT_PASSWORD'),
            'database': 'postgres'
        }
        self.connection = None

    def connect(self) -> bool:
        """Connect to the proxy"""
        try:
            logger.info(f"Connecting to proxy at {self.connection_params['host']}:{self.connection_params['port']}")
            self.connection = psycopg2.connect(**self.connection_params)
            logger.info("✅ Successfully connected to proxy")
            return True
        except Exception as e:
            logger.error(f"❌ Connection failed: {e}")
            return False

    def disconnect(self):
        """Disconnect from proxy"""
        if self.connection:
            self.connection.close()
            self.connection = None
            logger.info("Disconnected from proxy")

    def execute_query(self, sql: str, description: str, params: Optional[Dict] = None) -> Dict[str, Any]:
        """Execute a query and return results with metadata"""
        if not self.connection:
            return {'success': False, 'error': 'Not connected'}

        try:
            logger.info(f"🔍 Testing: {description}")
            logger.debug(f"Query: {sql[:200]}{'...' if len(sql) > 200 else ''}")

            cursor = self.connection.cursor()
            start_time = time.time()

            # Execute query
            cursor.execute(sql)
            execution_time = time.time() - start_time

            # Get results
            if sql.strip().upper().startswith('SELECT'):
                results = cursor.fetchall()
                columns = [desc[0] for desc in cursor.description] if cursor.description else []

                logger.info(f"✅ Success: {len(results)} rows in {execution_time:.3f}s")
                if results and len(results) <= 5:  # Show small result sets
                    for i, row in enumerate(results):
                        logger.info(f"   Row {i+1}: {dict(zip(columns, row))}")
                elif results:
                    logger.info(f"   Sample row: {dict(zip(columns, results[0]))}")

                cursor.close()
                return {
                    'success': True,
                    'rows': len(results),
                    'columns': columns,
                    'execution_time': execution_time,
                    'data': results[:10]  # First 10 rows only
                }
            else:
                self.connection.commit()
                logger.info(f"✅ Success: Non-SELECT query completed in {execution_time:.3f}s")
                cursor.close()
                return {
                    'success': True,
                    'execution_time': execution_time
                }

        except Exception as e:
            logger.error(f"❌ Query failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'execution_time': time.time() - start_time if 'start_time' in locals() else 0
            }

    def test_basic_connectivity(self) -> bool:
        """Test basic database connectivity"""
        logger.info("=" * 60)
        logger.info("🧪 BASIC CONNECTIVITY TESTS")
        logger.info("=" * 60)

        basic_tests = [
            ("SELECT current_database()", "Current database"),
            ("SELECT current_user", "Current user"),
            ("SELECT version()", "Database version"),
            ("SELECT current_timestamp", "Current timestamp"),
            ("SELECT 1 + 1 as simple_calc", "Simple calculation"),
        ]

        passed = 0
        for sql, desc in basic_tests:
            result = self.execute_query(sql, desc)
            if result['success']:
                passed += 1
            print()

        logger.info(f"Basic connectivity: {passed}/{len(basic_tests)} tests passed")
        return passed == len(basic_tests)

    def test_meta_tables_access(self) -> bool:
        """Test access to meta schema tables used in regression stats"""
        logger.info("=" * 60)
        logger.info("🔍 META SCHEMA TABLES ACCESS TESTS")
        logger.info("=" * 60)

        meta_tables = [
            'meta.testset_regression_result',
            'meta.test_runner_mapping',
            'meta.test_results_snapshot',
            'meta.test_results_events_dummy',
            'meta.test_results'
        ]

        passed = 0
        for table in meta_tables:
            # Test table existence and basic structure
            sql = f"SELECT COUNT(*) as row_count FROM {table} LIMIT 1"
            result = self.execute_query(sql, f"Check {table} accessibility")

            if result['success']:
                passed += 1
                # Get table info
                info_sql = f"""
                SELECT column_name, data_type
                FROM information_schema.columns
                WHERE table_schema = 'meta'
                AND table_name = '{table.split('.')[1]}'
                LIMIT 5
                """
                info_result = self.execute_query(info_sql, f"Get {table} column info")
            print()

        logger.info(f"Meta tables access: {passed}/{len(meta_tables)} tables accessible")
        return passed > 0  # At least some tables should be accessible

    def test_regression_stat_queries(self) -> bool:
        """Test actual queries from the regression stats module"""
        logger.info("=" * 60)
        logger.info("📊 REGRESSION STATS REAL QUERIES")
        logger.info("=" * 60)

        # Calculate date range (last 7 days for testing)
        end_date = datetime.now()
        start_date = end_date - timedelta(days=7)
        start_date_str = start_date.strftime('%Y%m%d')
        end_date_str = end_date.strftime('%Y%m%d')

        # Real queries from the regression stats module
        real_queries = [
            {
                'sql': """
                    SELECT COUNT(*) as total_records
                    FROM meta.testset_regression_result
                    WHERE SUBSTRING(testset_run_id FROM 1 FOR 8) >= %(start_date)s
                    LIMIT 100
                """,
                'description': 'Count recent regression results',
                'params': {'start_date': start_date_str}
            },
            {
                'sql': """
                    SELECT DISTINCT testset_run_wf
                    FROM meta.testset_regression_result
                    ORDER BY testset_run_wf
                    LIMIT 10
                """,
                'description': 'Get distinct workflow names',
                'params': None
            },
            {
                'sql': """
                    SELECT test_case_id, test_set, test_profile
                    FROM meta.test_runner_mapping
                    WHERE test_profile IS NOT NULL
                    LIMIT 5
                """,
                'description': 'Sample test runner mapping data',
                'params': None
            },
            {
                'sql': """
                    SELECT
                        COUNT(*) as total_mapped_tests,
                        COUNT(DISTINCT test_set) as distinct_test_sets,
                        COUNT(DISTINCT test_profile) as distinct_profiles
                    FROM meta.test_runner_mapping
                """,
                'description': 'Test runner mapping statistics',
                'params': None
            },
            {
                'sql': """
                    SELECT assertion_results, COUNT(*) as count
                    FROM meta.test_results_snapshot
                    WHERE testset_run_id IS NOT NULL
                    GROUP BY assertion_results
                    ORDER BY count DESC
                    LIMIT 10
                """,
                'description': 'Assertion results distribution',
                'params': None
            },
            {
                'sql': """
                    SELECT
                        SUBSTRING(testset_run_id FROM 1 FOR 8) as run_date,
                        COUNT(*) as daily_runs
                    FROM meta.testset_regression_result
                    WHERE SUBSTRING(testset_run_id FROM 1 FOR 8) >= %(start_date)s
                    GROUP BY SUBSTRING(testset_run_id FROM 1 FOR 8)
                    ORDER BY run_date DESC
                    LIMIT 7
                """,
                'description': 'Daily regression run counts',
                'params': {'start_date': start_date_str}
            }
        ]

        passed = 0
        for i, query_info in enumerate(real_queries, 1):
            logger.info(f"\n--- Query {i}/{len(real_queries)} ---")

            # Handle parameterized queries
            sql = query_info['sql']
            if query_info['params']:
                try:
                    cursor = self.connection.cursor()
                    cursor.execute(sql, query_info['params'])
                    results = cursor.fetchall()
                    columns = [desc[0] for desc in cursor.description] if cursor.description else []
                    cursor.close()

                    logger.info(f"✅ {query_info['description']}: {len(results)} rows")
                    if results and len(results) <= 3:
                        for j, row in enumerate(results):
                            logger.info(f"   Row {j+1}: {dict(zip(columns, row))}")
                    passed += 1

                except Exception as e:
                    logger.error(f"❌ {query_info['description']}: {e}")
            else:
                result = self.execute_query(sql, query_info['description'])
                if result['success']:
                    passed += 1

        logger.info(f"\nRegression stats queries: {passed}/{len(real_queries)} queries successful")
        return passed > len(real_queries) // 2  # At least half should succeed

    def test_complex_joins_and_ctes(self) -> bool:
        """Test complex queries with JOINs and CTEs like in the original code"""
        logger.info("=" * 60)
        logger.info("🔗 COMPLEX QUERIES (JOINs & CTEs)")
        logger.info("=" * 60)

        complex_queries = [
            {
                'sql': """
                    WITH recent_runs AS (
                        SELECT testset_run_id, testset_run_wf
                        FROM meta.testset_regression_result
                        WHERE SUBSTRING(testset_run_id FROM 1 FOR 8) >=
                            TO_CHAR(CURRENT_DATE - INTERVAL '7 days', 'YYYYMMDD')
                        LIMIT 10
                    )
                    SELECT COUNT(*) as recent_run_count FROM recent_runs
                """,
                'description': 'CTE with recent runs'
            },
            {
                'sql': """
                    SELECT
                        trm.test_set,
                        COUNT(trs.test_case_id) as snapshot_count
                    FROM meta.test_runner_mapping trm
                    LEFT JOIN meta.test_results_snapshot trs
                        ON trm.test_case_id = trs.test_case_id
                    WHERE trm.test_set IS NOT NULL
                    GROUP BY trm.test_set
                    ORDER BY snapshot_count DESC
                    LIMIT 5
                """,
                'description': 'JOIN between runner mapping and results snapshot'
            },
            {
                'sql': """
                    SELECT
                        COUNT(DISTINCT testset_run_id) as unique_runs,
                        COUNT(*) as total_records,
                        MIN(testset_run_id) as earliest_run,
                        MAX(testset_run_id) as latest_run
                    FROM meta.testset_regression_result
                    WHERE testset_run_wf IS NOT NULL
                """,
                'description': 'Aggregation with multiple functions'
            }
        ]

        passed = 0
        for i, query_info in enumerate(complex_queries, 1):
            logger.info(f"\n--- Complex Query {i}/{len(complex_queries)} ---")
            result = self.execute_query(query_info['sql'], query_info['description'])
            if result['success']:
                passed += 1

        logger.info(f"\nComplex queries: {passed}/{len(complex_queries)} queries successful")
        return passed > 0

    def run_comprehensive_test(self) -> bool:
        """Run all test suites"""
        if not self.connect():
            return False

        logger.info("🚀 STARTING COMPREHENSIVE REAL DATABASE TESTS")
        logger.info("Testing proxy connectivity to real Aurora database via MCP")
        logger.info("Using actual queries from testset_reg_stats module")

        test_results = []

        try:
            # Run test suites
            test_results.append(("Basic Connectivity", self.test_basic_connectivity()))
            test_results.append(("Meta Tables Access", self.test_meta_tables_access()))
            test_results.append(("Regression Stats Queries", self.test_regression_stat_queries()))
            test_results.append(("Complex Queries", self.test_complex_joins_and_ctes()))

            # Summary
            logger.info("=" * 60)
            logger.info("📋 COMPREHENSIVE TEST RESULTS SUMMARY")
            logger.info("=" * 60)

            total_passed = 0
            for test_name, passed in test_results:
                status = "✅ PASSED" if passed else "❌ FAILED"
                logger.info(f"{test_name}: {status}")
                if passed:
                    total_passed += 1

            overall_success = total_passed >= 3  # Need at least 3/4 to pass
            logger.info("=" * 60)
            logger.info(f"OVERALL RESULT: {total_passed}/{len(test_results)} test suites passed")

            if overall_success:
                logger.info("🎉 PROXY SUCCESSFULLY CONNECTED TO REAL AURORA DATABASE!")
                logger.info("✅ MCP bridge is working correctly")
                logger.info("✅ Real queries are executing successfully")
            else:
                logger.warning("⚠️  Some tests failed - check MCP configuration")
                logger.info("💡 Ensure Superset MCP credentials are properly configured")

            return overall_success

        except Exception as e:
            logger.error(f"Test suite error: {e}")
            return False
        finally:
            self.disconnect()

    def interactive_query_mode(self):
        """Interactive mode for testing custom queries"""
        if not self.connect():
            return

        logger.info("🔧 INTERACTIVE QUERY MODE")
        logger.info("Enter SQL queries to test against real database")
        logger.info("Type 'quit' or 'exit' to stop")
        logger.info("Type 'help' for available meta tables")

        while True:
            try:
                query = input("\nSQL> ").strip()

                if query.lower() in ['quit', 'exit', 'q']:
                    break
                elif query.lower() == 'help':
                    logger.info("Available meta tables:")
                    logger.info("- meta.testset_regression_result")
                    logger.info("- meta.test_runner_mapping")
                    logger.info("- meta.test_results_snapshot")
                    logger.info("- meta.test_results_events_dummy")
                    logger.info("- meta.test_results")
                    continue
                elif not query:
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

    parser = argparse.ArgumentParser(description="Real Database Query Tester for Superset Bridge Proxy")
    parser.add_argument('--interactive', '-i', action='store_true',
                       help='Run in interactive mode')
    parser.add_argument('--basic-only', action='store_true',
                       help='Run only basic connectivity tests')
    parser.add_argument('--meta-only', action='store_true',
                       help='Test only meta table access')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Verbose logging')

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    tester = RealQueryTester()

    if args.interactive:
        tester.interactive_query_mode()
    elif args.basic_only:
        tester.connect()
        success = tester.test_basic_connectivity()
        tester.disconnect()
        sys.exit(0 if success else 1)
    elif args.meta_only:
        tester.connect()
        success = tester.test_meta_tables_access()
        tester.disconnect()
        sys.exit(0 if success else 1)
    else:
        success = tester.run_comprehensive_test()
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
