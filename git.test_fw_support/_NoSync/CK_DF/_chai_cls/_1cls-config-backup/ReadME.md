Notes:
    Aurora tables were backed up successfully using /workspace/git.test_fw_support/_NoSync/CK_DF/_chai_cls/cls-config-backup/aurora_table_backup_restore CLS.py
    But Code has issues after aurora backup in redshift backup.
    Files are attached to https://macquarie.atlassian.net/browse/CGMDATAT-3360?focusedCommentId=4790627
    Files are also uploaded to S3. Path in below logs.


root@ckuma2:/lot# python backup.py
usage: backup.py [-h] [--backup] [--restore TABLE] [--test_case_id ID]

Aurora Table Backup/Restore Tool

options:
  -h, --help         show this help message and exit
  --backup           Backup tables to .json and .csv
  --restore TABLE    Restore a table from backup
  --test_case_id ID  Test case ID for restore
root@ckuma2:/lot#
root@ckuma2:/lot#
root@ckuma2:/lot# python backup.py --backup
Backed up meta.test_runner_mapping to ./aurora_backups/meta_test_runner_mapping.json and ./aurora_backups/meta_test_runner_mapping.csv
Backed up meta.rs_cls_mapping_automation to ./aurora_backups/meta_rs_cls_mapping_automation.json and ./aurora_backups/meta_rs_cls_mapping_automation.csv
Backed up meta.rs_cls_mapping to ./aurora_backups/meta_rs_cls_mapping.json and ./aurora_backups/meta_rs_cls_mapping.csv
Backed up meta.rs_rls_policy_master to ./aurora_backups/meta_rs_rls_policy_master.json and ./aurora_backups/meta_rs_rls_policy_master.csv
Backed up meta.rs_rls_policy_mapping to ./aurora_backups/meta_rs_rls_policy_mapping.json and ./aurora_backups/meta_rs_rls_policy_mapping.csv


Traceback (most recent call last):
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py", line 144, in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py", line 3319, in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 448, in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 1272, in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 712, in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/impl.py", line 178, in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/util/langhelpers.py", line 122, in __exit__
    raise exc_value.with_traceback(exc_tb)
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/impl.py", line 176, in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 389, in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 674, in __init__
    self.__connect()
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 900, in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/util/langhelpers.py", line 122, in __exit__
    raise exc_value.with_traceback(exc_tb)
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 896, in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/create.py", line 667, in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py", line 630, in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/psycopg2/__init__.py", line 122, in connect
    conn = _connect(dsn, connection_factory=connection_factory, **kwasync)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
psycopg2.OperationalError: connection to server at "redshift.evn.redshift.syd.quasar.non.s1.macquarie.com" (10.164.251.112), port 3306 failed: Connection timed out
        Is the server running on that host and accepting TCP/IP connections?
connection to server at "redshift.evn.redshift.syd.quasar.non.s1.macquarie.com" (10.164.254.55), port 3306 failed: Connection timed out
        Is the server running on that host and accepting TCP/IP connections?


The above exception was the direct cause of the following exception:

Traceback (most recent call last):
  File "/lot/backup.py", line 145, in <module>
    backup_tables()
  File "/lot/backup.py", line 94, in backup_tables
    df = pd.read_sql_query(f'SELECT * FROM {table}', conn_rs)
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/pandas/io/sql.py", line 525, in read_sql_query
    with pandasSQL_builder(con) as pandas_sql:
         ^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/pandas/io/sql.py", line 906, in pandasSQL_builder
    return SQLDatabase(con, schema, need_transaction)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/pandas/io/sql.py", line 1636, in __init__
    con = self.exit_stack.enter_context(con.connect())
                                        ^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py", line 3295, in connect
    return self._connection_cls(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py", line 146, in __init__
    Connection._handle_dbapi_exception_noconnection(
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py", line 2450, in _handle_dbapi_exception_noconnection
    raise sqlalchemy_exception.with_traceback(exc_info[2]) from e
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py", line 144, in __init__
    self._dbapi_connection = engine.raw_connection()
                             ^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/base.py", line 3319, in raw_connection
    return self.pool.connect()
           ^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 448, in connect
    return _ConnectionFairy._checkout(self)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 1272, in _checkout
    fairy = _ConnectionRecord.checkout(pool)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 712, in checkout
    rec = pool._do_get()
          ^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/impl.py", line 178, in _do_get
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/util/langhelpers.py", line 122, in __exit__
    raise exc_value.with_traceback(exc_tb)
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/impl.py", line 176, in _do_get
    return self._create_connection()
           ^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 389, in _create_connection
    return _ConnectionRecord(self)
           ^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 674, in __init__
    self.__connect()
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 900, in __connect
    with util.safe_reraise():
         ^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/util/langhelpers.py", line 122, in __exit__
    raise exc_value.with_traceback(exc_tb)
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/pool/base.py", line 896, in __connect
    self.dbapi_connection = connection = pool._invoke_creator(self)
                                         ^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/create.py", line 667, in connect
    return dialect.connect(*cargs_tup, **cparams)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/sqlalchemy/engine/default.py", line 630, in connect
    return self.loaded_dbapi.connect(*cargs, **cparams)  # type: ignore[no-any-return]  # NOQA: E501
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/site-packages/psycopg2/__init__.py", line 122, in connect
    conn = _connect(dsn, connection_factory=connection_factory, **kwasync)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
sqlalchemy.exc.OperationalError: (psycopg2.OperationalError) connection to server at "redshift.evn.redshift.syd.quasar.non.s1.macquarie.com" (10.164.251.112), port 3306 failed: Connection timed out
        Is the server running on that host and accepting TCP/IP connections?
connection to server at "redshift.evn.redshift.syd.quasar.non.s1.macquarie.com" (10.164.254.55), port 3306 failed: Connection timed out
        Is the server running on that host and accepting TCP/IP connections?

(Background on this error at: https://sqlalche.me/e/20/e3q8)
root@ckuma2:/lot#
root@ckuma2:/lot#
root@ckuma2:/lot# ls
aurora_backups  backup.py
root@ckuma2:/lot#
root@ckuma2:/lot# cd aurora_backups/
root@ckuma2:/lot/aurora_backups# ls
meta_rs_cls_mapping.csv   meta_rs_cls_mapping_automation.csv   meta_rs_rls_policy_mapping.csv   meta_rs_rls_policy_master.csv   meta_test_runner_mapping.csv
meta_rs_cls_mapping.json  meta_rs_cls_mapping_automation.json  meta_rs_rls_policy_mapping.json  meta_rs_rls_policy_master.json  meta_test_runner_mapping.json
root@ckuma2:/lot/aurora_backups#
root@ckuma2:/lot/aurora_backups#
root@ckuma2:/lot/aurora_backups# ls -l -m
meta_rs_cls_mapping.csv, meta_rs_cls_mapping.json, meta_rs_cls_mapping_automation.csv, meta_rs_cls_mapping_automation.json, meta_rs_rls_policy_mapping.csv, meta_rs_rls_policy_mapping.json, meta_rs_rls_policy_master.csv,
meta_rs_rls_policy_master.json, meta_test_runner_mapping.csv, meta_test_runner_mapping.json
root@ckuma2:/lot/aurora_backups# ls -l
total 2540
-rw-r--r--. 1 root root 388563 Aug  4 04:12 meta_rs_cls_mapping.csv
-rw-r--r--. 1 root root 712777 Aug  4 04:12 meta_rs_cls_mapping.json
-rw-r--r--. 1 root root  15590 Aug  4 04:12 meta_rs_cls_mapping_automation.csv
-rw-r--r--. 1 root root  38300 Aug  4 04:12 meta_rs_cls_mapping_automation.json
-rw-r--r--. 1 root root 213266 Aug  4 04:12 meta_rs_rls_policy_mapping.csv
-rw-r--r--. 1 root root 234993 Aug  4 04:12 meta_rs_rls_policy_mapping.json
-rw-r--r--. 1 root root  44991 Aug  4 04:12 meta_rs_rls_policy_master.csv
-rw-r--r--. 1 root root  64290 Aug  4 04:12 meta_rs_rls_policy_master.json
-rw-r--r--. 1 root root 333195 Aug  4 04:12 meta_test_runner_mapping.csv
-rw-r--r--. 1 root root 534457 Aug  4 04:12 meta_test_runner_mapping.json
root@ckuma2:/lot/aurora_backups#
root@ckuma2:/lot/aurora_backups#
root@ckuma2:/lot/aurora_backups# aws s3 cp . s3://quasar-datalake-evns-s3-2-1213bbfd7024/db_backup/cls/bulk_config_backup/ --recursive
upload: ./meta_rs_cls_mapping_automation.csv to s3://quasar-datalake-evns-s3-2-1213bbfd7024/db_backup/cls/bulk_config_backup/meta_rs_cls_mapping_automation.csv
upload: ./meta_rs_cls_mapping.csv to s3://quasar-datalake-evns-s3-2-1213bbfd7024/db_backup/cls/bulk_config_backup/meta_rs_cls_mapping.csv
upload: ./meta_rs_rls_policy_mapping.csv to s3://quasar-datalake-evns-s3-2-1213bbfd7024/db_backup/cls/bulk_config_backup/meta_rs_rls_policy_mapping.csv
upload: ./meta_test_runner_mapping.csv to s3://quasar-datalake-evns-s3-2-1213bbfd7024/db_backup/cls/bulk_config_backup/meta_test_runner_mapping.csv
upload: ./meta_rs_rls_policy_master.json to s3://quasar-datalake-evns-s3-2-1213bbfd7024/db_backup/cls/bulk_config_backup/meta_rs_rls_policy_master.json
upload: ./meta_rs_cls_mapping_automation.json to s3://quasar-datalake-evns-s3-2-1213bbfd7024/db_backup/cls/bulk_config_backup/meta_rs_cls_mapping_automation.json
upload: ./meta_rs_rls_policy_master.csv to s3://quasar-datalake-evns-s3-2-1213bbfd7024/db_backup/cls/bulk_config_backup/meta_rs_rls_policy_master.csv
upload: ./meta_test_runner_mapping.json to s3://quasar-datalake-evns-s3-2-1213bbfd7024/db_backup/cls/bulk_config_backup/meta_test_runner_mapping.json
upload: ./meta_rs_rls_policy_mapping.json to s3://quasar-datalake-evns-s3-2-1213bbfd7024/db_backup/cls/bulk_config_backup/meta_rs_rls_policy_mapping.json
upload: ./meta_rs_cls_mapping.json to s3://quasar-datalake-evns-s3-2-1213bbfd7024/db_backup/cls/bulk_config_backup/meta_rs_cls_mapping.json
root@ckuma2:/lot/aurora_backups#