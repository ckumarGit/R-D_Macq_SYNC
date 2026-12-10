"""
aurora_table_backup_restore CLS.py

Purpose:
    - Script for backing up and restoring specific tables from both Aurora and Redshift Aurora databases.
    - Provides connection functions for both databases using SQLAlchemy (connection details via environment variables).
    - Contains a preset list of tables to operate on.

Usage Instructions:
    1. Set the required environment variables for Aurora and Redshift Aurora connections (AURORA_ENDPOINT, AURORA_PASSWORD, REDSHIFT_ENDPOINT, REDSHIFT_PASSWORD, etc).
    2. Run the script to backup or restore tables as needed (see function calls in the script for details).
    3. Modify the table list as required for your backup/restore needs.

Note: This script is intended for use by developers or DB admins for manual or automated backup/restore operations involving both Aurora and Redshift Aurora.
"""
import os
import pandas as pd
from sqlalchemy import create_engine
import json

def get_aurora_conn():
    """
    Create and return a SQLAlchemy engine for connecting to the Aurora database.

    Input:
        None (uses environment variables for connection parameters)
    Output:
        SQLAlchemy Engine object for Aurora connection
    """
    AURORA_ENDPOINT = os.environ.get('AURORA_ENDPOINT', 'TEST_ENDPOINT')
    AURORA_PASSWORD = os.environ.get('AURORA_PASSWORD', 'TEST')
    AURORA_USERNAME = 'postgres'
    AURORA_PORT = '3306'
    AURORA_DBNAME = 'postgres'
    conn_str = f"postgresql://{AURORA_USERNAME}:{AURORA_PASSWORD}@{AURORA_ENDPOINT}:{AURORA_PORT}/{AURORA_DBNAME}"
    return create_engine(conn_str)

def get_rs_aurora_conn():
    """
    Create and return a SQLAlchemy engine for connecting to the RS Aurora database.

    Input:
        None (uses environment variables for connection parameters)
    Output:
        SQLAlchemy Engine object for RS Aurora connection
    """
    RS_AURORA_ENDPOINT = os.environ.get('REDSHIFT_ENDPOINT', 'TEST_RS_ENDPOINT')
    RS_AURORA_PASSWORD = os.environ.get('REDSHIFT_PASSWORD', 'TEST_RS')
    RS_AURORA_USERNAME = 'postgres'
    RS_AURORA_PORT = '3306'
    RS_AURORA_DBNAME = 'postgres'
    conn_str = f"postgresql://{RS_AURORA_USERNAME}:{RS_AURORA_PASSWORD}@{RS_AURORA_ENDPOINT}:{RS_AURORA_PORT}/{RS_AURORA_DBNAME}"
    return create_engine(conn_str)

# Preset list of table names to backup/restore
TABLES_TO_BACKUP = [
    'meta.test_runner_mapping',
    'meta.rs_cls_mapping_automation',
    'meta.rs_cls_mapping',
    'meta.rs_rls_policy_master',
    'meta.rs_rls_policy_mapping',
    # Add more table names as needed
]

RS_TABLES_TO_BACKUP = [
    'meta.user_access_on_table_columns',
    # Add more RS-specific table names as needed
]

BACKUP_DIR = './aurora_backups'
os.makedirs(BACKUP_DIR, exist_ok=True)

def backup_tables():
    """
    Backup all tables listed in TABLES_TO_BACKUP from Aurora to local .json and .csv files.

    Input:
        None (uses TABLES_TO_BACKUP and Aurora connection)
    Output:
        Creates .json and .csv files for each table in BACKUP_DIR
    """
    conn_aurora = get_aurora_conn()
    conn_rs = get_rs_aurora_conn()
    for table in TABLES_TO_BACKUP:
        df = pd.read_sql_query(f'SELECT * FROM {table}', conn_aurora)
        table_name = table.replace('.', '_')
        json_path = os.path.join(BACKUP_DIR, f'{table_name}.json')
        csv_path = os.path.join(BACKUP_DIR, f'{table_name}.csv')
        df.to_json(json_path, orient='records', lines=True)
        df.to_csv(csv_path, index=False)
        print(f'Backed up {table} to {json_path} and {csv_path}')
    
    for table in RS_TABLES_TO_BACKUP:
        df = pd.read_sql_query(f'SELECT * FROM {table}', conn_rs)
        table_name = table.replace('.', '_')
        json_path = os.path.join(BACKUP_DIR, f'{table_name}.json')
        csv_path = os.path.join(BACKUP_DIR, f'{table_name}.csv')
        df.to_json(json_path, orient='records', lines=True)
        df.to_csv(csv_path, index=False)
        print(f'Backed up {table} to {json_path} and {csv_path}')


def restore_table(table, test_case_id):
    """
    Restore records for a specific test_case_id from the .json backup file to the original Aurora table.

    Input:
        table (str): Table name (e.g., 'meta.test_runner_mapping')
        test_case_id (str): The test_case_id value to filter and restore
    Output:
        Restores matching records to the Aurora table, replacing any existing rows for that test_case_id
    """
    conn = get_aurora_conn()
    table_name = table.replace('.', '_')
    json_path = os.path.join(BACKUP_DIR, f'{table_name}.json')
    if not os.path.exists(json_path):
        print(f'Backup file {json_path} not found!')
        return
    with open(json_path, 'r') as f:
        records = [json.loads(line) for line in f]
    # Filter records by test_case_id if column exists
    if records and 'test_case_id' in records[0]:
        records = [r for r in records if r.get('test_case_id') == test_case_id]
    if not records:
        print(f'No records found for test_case_id={test_case_id} in {table}')
        return
    df = pd.DataFrame(records)
    # Delete existing rows for this test_case_id
    with conn.begin() as trans:
        if 'test_case_id' in df.columns:
            conn.execute(f"DELETE FROM {table} WHERE test_case_id = %s", (test_case_id,))
        # Insert backup rows
        df.to_sql(table.split('.')[-1], conn, schema=table.split('.')[0], if_exists='append', index=False)
    print(f'Restored {len(df)} rows to {table} for test_case_id={test_case_id}')

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Aurora Table Backup/Restore Tool')
    parser.add_argument('--backup', action='store_true', help='Backup tables to .json and .csv')
    parser.add_argument('--restore', metavar='TABLE', help='Restore a table from backup')
    parser.add_argument('--test_case_id', metavar='ID', help='Test case ID for restore')
    args = parser.parse_args()

    if args.backup:
        backup_tables()
    elif args.restore and args.test_case_id:
        restore_table(args.restore, args.test_case_id)
    else:
        parser.print_help()
