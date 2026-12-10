#!/usr/bin/env python3
"""
Client connection examples for Superset Bridge Proxy
Shows various ways to connect to the proxy using standard Aurora credentials
"""

import psycopg2
import os
from sqlalchemy import create_engine


def example_1_direct_psycopg2():
    """Example 1: Direct psycopg2 connection"""
    print("=== Example 1: Direct psycopg2 Connection ===")

    try:
        conn = psycopg2.connect(
            host='localhost',           # Proxy host
            port=3306,                  # Proxy port
            user='postgres',            # Expected username
            password='DEFAULT_PASSWORD', # Expected password (or from env)
            database='postgres'         # Expected database
        )

        cursor = conn.cursor()
        cursor.execute("SELECT 'Hello from Aurora via MCP!' as message, current_timestamp as time")
        result = cursor.fetchone()
        print(f"✅ Success: {result}")

        cursor.close()
        conn.close()

    except Exception as e:
        print(f"❌ Error: {e}")


def example_2_environment_variables():
    """Example 2: Using environment variables (your original approach)"""
    print("\n=== Example 2: Using Environment Variables ===")

    AURORA_USERNAME = 'postgres'
    AURORA_PORT = 3306
    AURORA_DBNAME = 'postgres'
    AURORA_PASSWORD = os.environ.get('AURORA_PASSWORD', 'DEFAULT_PASSWORD')
    AURORA_ENDPOINT = os.environ.get('AURORA_ENDPOINT', 'localhost')

    try:
        conn = psycopg2.connect(
            host=AURORA_ENDPOINT,
            port=AURORA_PORT,
            user=AURORA_USERNAME,
            password=AURORA_PASSWORD,
            database=AURORA_DBNAME
        )

        cursor = conn.cursor()
        cursor.execute("SELECT version() as db_version")
        result = cursor.fetchone()
        print(f"✅ Success: {result}")

        cursor.close()
        conn.close()

    except Exception as e:
        print(f"❌ Error: {e}")


def example_3_sqlalchemy():
    """Example 3: Using SQLAlchemy ORM"""
    print("\n=== Example 3: SQLAlchemy Connection ===")

    try:
        # Build connection URL
        user = 'postgres'
        password = os.environ.get('AURORA_PASSWORD', 'DEFAULT_PASSWORD')
        host = os.environ.get('AURORA_ENDPOINT', 'localhost')
        port = os.environ.get('AURORA_PORT', '3306')
        database = 'postgres'

        connection_url = f'postgresql://{user}:{password}@{host}:{port}/{database}'
        engine = create_engine(connection_url)

        with engine.connect() as conn:
            result = conn.execute("SELECT current_database() as current_db, current_user as current_user_name")
            row = result.fetchone()
            print(f"✅ Success: Database={row[0]}, User={row[1]}")

    except Exception as e:
        print(f"❌ Error: {e}")


def example_4_connection_pooling():
    """Example 4: Connection pooling"""
    print("\n=== Example 4: Connection Pool ===")

    try:
        from psycopg2 import pool

        # Create connection pool
        connection_pool = psycopg2.pool.SimpleConnectionPool(
            minconn=1,
            maxconn=5,
            host='localhost',
            port=3306,
            user='postgres',
            password=os.environ.get('AURORA_PASSWORD', 'DEFAULT_PASSWORD'),
            database='postgres'
        )

        # Get connection from pool
        conn = connection_pool.getconn()

        cursor = conn.cursor()
        cursor.execute("SELECT 'Pooled connection success!' as message")
        result = cursor.fetchone()
        print(f"✅ Success: {result}")

        cursor.close()
        connection_pool.putconn(conn)  # Return to pool
        connection_pool.closeall()

    except Exception as e:
        print(f"❌ Error: {e}")


def example_5_batch_queries():
    """Example 5: Multiple queries in one connection"""
    print("\n=== Example 5: Batch Queries ===")

    try:
        conn = psycopg2.connect(
            host='localhost',
            port=3306,
            user='postgres',
            password=os.environ.get('AURORA_PASSWORD', 'DEFAULT_PASSWORD'),
            database='postgres'
        )

        cursor = conn.cursor()

        queries = [
            "SELECT 1 as first_query",
            "SELECT 'test' as second_query",
            "SELECT current_timestamp as third_query"
        ]

        for i, query in enumerate(queries, 1):
            cursor.execute(query)
            result = cursor.fetchone()
            print(f"✅ Query {i}: {result}")

        cursor.close()
        conn.close()

    except Exception as e:
        print(f"❌ Error: {e}")


if __name__ == "__main__":
    print("Superset Bridge Proxy - Client Connection Examples")
    print("=" * 60)
    print("Make sure the proxy is running: ./start_proxy.sh status")
    print("=" * 60)

    example_1_direct_psycopg2()
    example_2_environment_variables()
    example_3_sqlalchemy()
    example_4_connection_pooling()
    example_5_batch_queries()

    print("\n" + "=" * 60)
    print("All examples completed!")
    print("Your applications can now connect using standard Aurora parameters.")
    print("The proxy automatically handles SSL negotiation and routes queries via MCP.")
