#!/usr/bin/python3
# pytype: disable=import-error
import os
import sys
import time
import re
import subprocess
import logging
from datetime import datetime
import pandas as pd
import csv
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.sql import text
import shutil
import openpyxl
from msal import ConfidentialClientApplication
import requests
import json
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

logging.basicConfig(
    format="%(asctime)s %(levelname)-8s %(message)s",
    level=logging.INFO,
    datefmt="%Y-%m-%d %H:%M:%S",
)
SQLALCHEMY_SILENCE_UBER_WARNING=1

def get_current_ts(time_fmt=''):
    now = datetime.now()
    time = ''
    if time_fmt == 'timestamp':
        time = now.strftime("%Y-%m-%d %H:%M:%S")
    else:
        time = now.strftime("%Y%m%d%H%M%S")
    return time

def create_postgres_conn(connection_str):
    conn = create_engine(connection_str)
    return conn


def build_connection_str(username, password, host, port, dbname):
    conn_str = f"postgresql://{username}:{password}@{host}:{port}/{dbname}"
    return conn_str

def is_postgres_maint():
    start = "11:40"
    end = "12:40"
    currentDateAndTime = datetime.now()
    currentTime = currentDateAndTime.strftime("%H:%M")
    daynow = currentDateAndTime.weekday()
    maint_flag = False

    # Weekday for Monday is 0. Saturday and Sunday is 5 and 6.
    if daynow >= 5:
        if (
            (currentTime == start)
            or (currentTime > start and currentTime < end)
            or (currentTime == end)
        ):
            logging.info('pg_maint')
            maint_flag = True
    return maint_flag

def execute_query(conn, query):
    retries = 0
    while (retries < 3):
        try:
            conn.execute(query)
            break
        except Exception as error:
            retries = retries + 1
            if (retries < 3) and ('(psycopg2.errors.DeadlockDetected)' in str(error) or '(psycopg2.errors.InternalError_) Out of Memory' in str(error) or 'Serializable isolation violation on ' in str(error) or '(psycopg2.errors.InternalError_) Insufficient memory' in str(error) or '(psycopg2.errors.QueryCanceled)' in str(error) or '(psycopg2.OperationalError)' in str(error)):
                time.sleep(15)
                continue
            else:
                logging.error(f"Error running query - {query}. \n Error - {error}")
                raise Exception("ERROR: query could not run")

def exec_sql_retries(con, query, log_rowcount, stop_retry_except_str="", return_error_str=False):
    error_str = ""
    retries = 0
    while (retries < 8):
        try:
            rp1 = con.execute(text(query).execution_options(autocommit=True))
            if log_rowcount:
                try:
                    logging.info(f"...rows affected: {rp1.rowcount}")
                except: # noqa: E722
                    pass
            break
        except Exception as error:
            if stop_retry_except_str and stop_retry_except_str in str(error):
                break
            retries = retries + 1

            if (retries < 8):
                time.sleep(5)
                continue
            else:
                if return_error_str:
                    error_str = str(error)
                else:
                    logging.error("Error {}".format(error))
                    sys.exit(1)
    return error_str

def execute_postgres_query(conn, query, retry_count=3, retry_delay=15):
    for i in range(retry_count):
        try:
            df = pd.read_sql_query(query, con=conn)
            return df
        except Exception as exception:
            logging.error(str(exception))
            if i == retry_count - 1:
                raise Exception("ERROR: query could not run")
            elif ('(psycopg2.errors.DeadlockDetected)' in str(exception) or '(psycopg2.errors.InternalError_) Out of Memory' in str(exception) or 'Serializable isolation violation on ' in str(exception) or '(psycopg2.errors.InternalError_) Insufficient memory' in str(exception) or '(psycopg2.errors.QueryCanceled)' in str(exception) or '(psycopg2.OperationalError)' in str(exception)):
                logging.info(f"attempt {i+1}")
                time.sleep(retry_delay)
                continue
            else:
                raise Exception("ERROR: query could not run")
    raise Exception("ERROR: query could not run")

def get_file_list(path):
    folder_path = Path(path)
    files = [f for f in folder_path.iterdir() if f.is_file()]
    return files

def format_bussiness_date(business_date):
    ts_pattern_map = {8: "%Y%m%d", 12: "%Y%m%d%H%M", 14: "%Y%m%d%H%M%S"}
    kafka_ts_pattern_map = {8: "%d%m%Y", 12: "%d%m%Y%H%M", 14: "%d%m%Y%H%M%S"}
    fmt_business_date = ""

    try:
        fmt_business_date = datetime.strptime(business_date, ts_pattern_map[len(business_date)]).strftime("%Y%m%d")
    except ValueError as e:
        logging.warning(f'Invalid business date in filename: {e} on first attempt')
        try:
            fmt_business_date = datetime.strptime(business_date, kafka_ts_pattern_map[len(business_date)]).strftime("%Y%m%d")
        except ValueError as e:
            logging.error(f'Invalid business date in filename: {e} on final attempt')

    return fmt_business_date

def format_file_name(file_basename):
    fmt_file_name = ''
    try:
        file_name_splits = re.split(r'[^a-zA-Z0-9]', file_basename)
        file_name_splits = [s for s in file_name_splits if s]
        file_name_splits = '_'.join(file_name_splits)
        fmt_file_name = file_name_splits.lower()
    except ValueError as e:
        logging.error(f"Invalid file name value in filename {file_basename} due to {e}")

    return fmt_file_name

def get_log_id(con):
# obtain the next log id in meta.offline_file_processing_logs.
    new_id = 1
    query = 'select max(id) as id from meta.offline_file_processing_logs;'
    res = execute_postgres_query(con, query)
    if not res.empty and not res['id'].empty and res['id'][0] is not None:
        new_id = res['id'][0]+1
    return new_id

def initialise_file(con, uploaded_file, approver_name):
# parse the file name after downloading the file from sharepoint
    is_valid = False
    raw_schema = ''
    raw_table = ''
    file_path = ''
    file_name = ''
    file_ext = ''
    file_stem = ''
    log_id = None
    init_log_query = ''
    try:
        logging.info(f"Process {uploaded_file}")
        file_ext = uploaded_file.suffix
        uploaded_file = uploaded_file.name
        file_item = uploaded_file.split('-')
        init_log_query = ''
        log_id = get_log_id(con)
        if file_item and len(file_item) == 3:
            raw_schema = file_item[0]
            file_path = Path(file_item[1]+file_ext)
            file_name = file_path.name
            table_str = file_item[1]
            regexp = r"^(.*)_\d{8}$"
            match = re.match(regexp, table_str)
            if match and len(match.groups()) == 1:
                raw_table = match.groups()[0]
            else:
                logging.error("Failed to parse the table name")

            file_stem = file_path.stem
            is_valid = True
        else:
            logging.error(f"Failed to parse the data file {uploaded_file}")

        if is_valid:
            init_log_query = f'''
                insert into meta.offline_file_processing_logs(id, user_uploaded_file_name, status, plat_timestamp_utc, approver_email)
                values ({log_id}, '{str(uploaded_file)}', 'wip', '{get_current_ts('timestamp')}', '{approver_name}')
                '''
        else:
            init_log_query = f'''
                insert into meta.offline_file_processing_logs(id, user_uploaded_file_name, status, plat_timestamp_utc, approver_email)
                values ({log_id}, '{str(uploaded_file)}', 'data_file_rejected', '{get_current_ts('timestamp')}', '{approver_name}')
                '''
        execute_query(con, init_log_query)

    except Exception as e:
        logging.error(f"ERROR failed to initialize log for {str(uploaded_file)} due to the error {e}")

    return raw_schema, raw_table, file_path, file_name, file_ext, file_stem, log_id

def pre_check(local_path):
    # check if the file is a valid csv or xlsx file
    chk_rst = False
    try:
        regexp = r"^(.*)_(\d{8})-(\d{14})\.(csv|xlsx)$"
        match = re.match(regexp, str(local_path))
        if match and len(match.groups()) == 4:
            file_extension = match.groups()[3]
            if file_extension == 'csv':
                chk_rst = True
            elif file_extension == 'xlsx':
                excel_file = openpyxl.load_workbook(str(local_path))
                if len(excel_file.sheetnames) == 1:
                    chk_rst = True
                else:
                    logging.error(f"ERROR: The excel file {str(local_path)} has {len(excel_file.sheetnames)} sheets, which is more than one sheet")
            else:
                logging.error(f"ERROR: The file {str(local_path)} is not a valid file type")
        else:
            logging.error(f"ERROR: The file {str(local_path)} is not a valid file name")
    except Exception as e:
        logging.error(f'Failed to pre-check file {str(local_path)} due to {e}')
    return chk_rst

def preprocess_file(file_ext, renamed_file_path):
    # convert the file from xlsx to csv
    outfile_path = ''
    try:
        if file_ext == '.xlsx':
            renamed_file = str(renamed_file_path)[:-5] + '.csv'
            preprocess_cmd = f"python3 /home/pynonroot/excel_to_csv.py '{renamed_file_path}' '{renamed_file}'"
            preprocess_result = subprocess.Popen(preprocess_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
            preprocess_out, error = preprocess_result.communicate()
            if preprocess_result.returncode != 0:
                logging.error(f"Failed to preprocess file: {renamed_file_path} with file type: {file_ext}, Subprocess output: {preprocess_out.decode('utf-8').strip()}, Subprocess error: {error.decode('utf-8').strip()}")
            else:
                outfile_path = Path(renamed_file)
                logging.info(f"Successfully preprocess file {renamed_file_path}, the output file is {outfile_path}")
        else:
            outfile_path = renamed_file_path

    except Exception as e:
        logging.error(f"Failed to preprocess file: {renamed_file_path} with file type: {file_ext}")
        raise e

    return outfile_path

def rename_files(con, file_stem, file_ext, raw_schema, raw_table, LDAPBINDUSER, log_id):
    # generate the file name for data file and ctl file
    logging.info(f"Start renaming file {file_stem}{file_ext}")

    try:
        regexp = r"^(.*)_(\d{8})$"
        upload_date = get_current_ts()
        match = re.match(regexp, file_stem)
        renamed_file_name = ''
        renamed_ctl_name = ''
        data_file_name_regex = ''
        ctl_file_name_regex = ''
        if match and len(match.groups()) == 2:
            basename = match.groups()[0]
            business_date = match.groups()[1]
            fmt_file_name = format_file_name(basename)
            fmt_business_date = format_bussiness_date(business_date)
            if fmt_file_name and fmt_business_date and upload_date:
                file_name_suffix = f"{upload_date}_data{file_ext}"
                ctl_name_suffix = f"{upload_date}_ctl.csv"
                renamed_file_name = f"{fmt_file_name}_{fmt_business_date}_{file_name_suffix}"
                renamed_ctl_name = f"{fmt_file_name}_{fmt_business_date}_{ctl_name_suffix}"
                if file_ext == '.xlsx':
                    file_ext = '.csv'
                data_file_name_regex = '^' + fmt_file_name + '_([0-9]{8})_([0-9]{14})_data' + file_ext + '$'
                ctl_file_name_regex = '^' + fmt_file_name + '_([0-9]{8})_([0-9]{14})_ctl' + file_ext + '$'
                logging.info(f"data file name: {data_file_name_regex}, ctil file name {ctl_file_name_regex}")
                if file_ext == '.xlsx':
                    key_name = renamed_file_name[:-5] + '.csv'
                else:
                    key_name = renamed_file_name
                s3_object_key = f"landing/apisrvrdata/{LDAPBINDUSER}/{raw_schema}/{raw_table}/{key_name}"
        else:
            logging.error(f"Failed to parse the file name {str(file_stem)}")
        try:
            update_query = f"update meta.offline_file_processing_logs set everest_generated_file_name='{renamed_file_name}', ctl_file_name='{renamed_ctl_name}' where id={log_id}"
            execute_query(con,update_query)
        except Exception as e:
            logging.error(f"Failed to update file_name_formatting_completed log: {log_id} for {file_stem}.{file_ext} due to the error {e}")
    except Exception as e:
        logging.error(f"Failed to rename file log: {log_id} for {file_stem}.{file_ext} due to {e}")
        update_status(con, 'file_name_formatting_failed', log_id)
        raise e

    return renamed_file_name, renamed_ctl_name, data_file_name_regex, ctl_file_name_regex, s3_object_key

def get_configs(file_type):
    logging.info(f"Start getting the config for the file type {file_type}")
    config = dict()
    config['cmd'] = '/xsv count'
    config['ctl_header'] = ["file_name", "record_count"]
    return config

def generate_ctl_file(con, local, file_ext, renamed_ctl_name, preprocessed_file_path, file_path, log_id):
    # generate the ctl file for the data file.
    try:
        file_name = ""
        if file_path:
            logging.info(f"Start processing ctl files and data files for {file_path}")
            file_name = file_path.name
            config = get_configs(file_ext)
            ctl_check_cmd = f"{config['cmd']} {str(preprocessed_file_path)}"
            logging.info(ctl_check_cmd)
            ctl_check_result = subprocess.Popen(ctl_check_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
            ctl_check_out, error = ctl_check_result.communicate()
            if ctl_check_result.returncode != 0:
                logging.error(f"ERROR failed to create ctl check record for file: {file_name}, ctl_check_out output: {ctl_check_out.decode('utf-8').strip()}, Subprocess error: {error.decode('utf-8').strip()}")

            ctl_check = int(ctl_check_out.decode('utf-8'))
            with open(f'{local}/{renamed_ctl_name}', 'w') as f:
                writer = csv.writer(f)
                writer.writerow(config['ctl_header'])
                writer.writerow([preprocessed_file_path.name, str(ctl_check)])
        else:
            logging.error(f"ERROR failed to create ctl file for file: {file_name}")

    except Exception as e:
        logging.error(f"ERROR failed to generate ctl file log: {log_id} for {file_path} due to the error {e}")
        update_status(con, 'ctl_file_generation_failed', log_id)
        raise e


def upload(raw_schema, raw_table, file_name, LDAPBINDUSER, LDAP_PWD):
    retry_max=2
    retry=0
    while retry <= retry_max:
        file_payload ={'dataFile': (file_name, open(file_name, 'rb'), 'text/csv')}
        upload_endpoint = f'http://plat-api.auth.svc.cluster.local:80/{raw_schema}/{raw_table}/file'
        headers = {'accept': 'txt/plain'}
        response = requests.post(url=upload_endpoint, headers=headers, files=file_payload, verify='/ca-bundle.crt', auth=(LDAPBINDUSER, LDAP_PWD))
        if response.status_code != 200:
            logging.info(f"Attempt {retry + 1}: failed to upload {file_name} resulted in {response.status_code, response.text}, retrying....")
            retry += 1
            time.sleep(10)
        else:
            logging.info(f"Successfully upload file {file_name} resulted in {response.status_code, response.text}")
            break
    return response.status_code

def safe_unlink(file_path):
    if isinstance(file_path, str):
        file_path = Path(file_path)

    if file_path.exists():
        try:
            file_path.unlink()
        except Exception as e:
            logging.error(f"An error occurred while trying to unlink the file: {e}")

def fetch_file_to_local(local, source_path):
    destination_path = ""
    file_name = ""
    if source_path:
        file_name = source_path.name
        destination_path = f'{local}/{file_name}'
        shutil.copy2(source_path, destination_path)
        logging.info(f"Copy file {file_name} to local")
    else:
        logging.error("File path is empty")

    return Path(destination_path)
  

def update_status(con, status, log_id):
    try:
        update_query = f'''
            update meta.offline_file_processing_logs set status='{status}' where id={log_id}
            '''
        execute_query(con,update_query)
    except Exception as e:
        logging.error(f'Failed to update state to {status} for log id: {log_id} due to {e}')

def process_file(con, local, uploaded_file, raw_schema, raw_table, file_path, file_name, file_ext, file_stem, email, LDAPBINDUSER, LDAP_PWD, log_id):
    try:
        renamed_file_name, renamed_ctl_name, data_file_name_regex, ctl_file_name_regex, s3_object_key = rename_files(con, file_stem, file_ext, raw_schema, raw_table, LDAPBINDUSER, log_id)
        # rename the original file, now it is path+file but should be file in the pod
        logging.info(renamed_file_name)
        renamed_file_path = Path(f'{local}/{renamed_file_name}')
        shutil.copy2(f"{str(uploaded_file)}", renamed_file_path)
        logging.info(f"Rename source file from {file_name} to {renamed_file_name}")
        outfile_path = preprocess_file(file_ext, renamed_file_path)
        if outfile_path:
            generate_ctl_file(con, local, file_ext, renamed_ctl_name, outfile_path, file_path, log_id)
            ctl_config_query = f"select 1 from meta.control_file_config where raw_schema='{raw_schema}' and raw_table='{raw_table}'"
            config_rst = execute_postgres_query(con, ctl_config_query)
            if config_rst.empty:
                update_status(con, "data_file_rejected", log_id)
                raise Exception(f"ERROR: control_file_config for raw_schema {raw_schema} and raw_table {raw_table} does not exist, the suggested data_file_name_regex is {data_file_name_regex} and ctl_file_name_regex is {ctl_file_name_regex}")

            control_file_rsp = upload(raw_schema, raw_table, f'{local}/{renamed_ctl_name}', LDAPBINDUSER, LDAP_PWD)
            data_file_rsp = upload(raw_schema, raw_table, str(outfile_path), LDAPBINDUSER, LDAP_PWD)
            if data_file_rsp != 200 or control_file_rsp != 200:
                logging.error(f"\x1b[31;20mERROR fail to upload files {uploaded_file} to s3 due to data file upload request code {data_file_rsp} or control file upload request code {control_file_rsp}\x1b[0m")
                update_status(con, "everest_ingestion_failed", log_id)
                raise Exception(f"ERROR fail to upload files {uploaded_file} to s3 due to data file upload request code {data_file_rsp} or control file upload request code {control_file_rsp}")
            else:
                logging.info(f"Success upload file {file_name}")
                update_status(con, "done", log_id)
                try:
                    update_query = f'''
                        update meta.offline_file_processing_logs set s3_object_key='{s3_object_key}' where id={log_id}
                        '''
                    execute_query(con,update_query)
                except Exception as e:
                    logging.error(f'File is ingested but failed to update meta.offline_file_processing_logs - s3_object_key to {s3_object_key} for log id: {log_id} due to {e}')
        logging.info(f"Finish process file {uploaded_file}")
    except Exception as e:
        logging.error(f"Failed to process file {uploaded_file}")
        raise e

def get_session_token(TENANT_ID, CLIENT_ID, CLIENT_SECRET):
    AUTHORITY = f"https://login.microsoftonline.com/{TENANT_ID}"
    SCOPES = ["https://graph.microsoft.com/.default"]
    app = ConfidentialClientApplication(
        client_id=CLIENT_ID,
        client_credential=CLIENT_SECRET,
        authority=AUTHORITY,
    )
    token_response = app.acquire_token_for_client(scopes=SCOPES)
    if not token_response:
        raise Exception("No response from token acquisition")

    access_token = token_response.get("access_token")
    if not access_token:
        raise Exception("Access token not found")

    return access_token

def send_request(url, token):
    headers = {"Authorization": f"Bearer {token}"}
    max_attempt = 3
    retry_delay = 2
    for attempt in range(max_attempt):
        try:
            response = requests.get(url, headers=headers)

            if response.status_code != 200:
                raise Exception(f"failed to call api: {url}, http code: {response.status_code} , response: {response.text}")
            else:
                data = response.json()
                return data
        except Exception as e:
            logging.error(f"Attempt {attempt + 1}: failed due to {e}")

        if attempt < max_attempt:
            time.sleep(retry_delay)

    raise Exception(f"Failed to call API after {max_attempt} attempts: {url}")

def get_drive_list(token, SHAREPOINT_DOMAIN, SITE_PATH, default_drive="Document Library"):
    drive_id = ""
    site_req_url = f"https://graph.microsoft.com/v1.0/sites/{SHAREPOINT_DOMAIN}:{SITE_PATH}"
    site_data = send_request(site_req_url, token)
    if not site_data:
        raise Exception(f"failed to obtain site id with {site_req_url}")

    site_id = site_data.get("id")
    logging.info(f"Get site id for {SHAREPOINT_DOMAIN}:{SITE_PATH}: {site_id}")
    if site_id:
        drive_req_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/drives"
        drive_data = send_request(drive_req_url, token)
        for drive in drive_data["value"]:
            if drive["name"] == default_drive:
                drive_id = drive['id']
                break

    if drive_id:
        logging.info(f"Get drive id for {default_drive}: {drive_id}")
    else:
        raise Exception(f"failed to obtain drive id for {default_drive}")

    return drive_id

def get_offline_folder(token, drive_id, offline_folder_name = 'offline_data_load'):
    offline_folder_id = ""
    url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/root/children"
    data = send_request(url, token)
    if not data:
        raise Exception(f"failed to obtain subfolder id with {url}")

    for item in data["value"]:
        if item["name"] == offline_folder_name:
            offline_folder_id = item['id']
            break

    if offline_folder_id:
        logging.info(f"Get offline_folder_id: {offline_folder_id}")
    else:
        raise Exception("failed to obtain offline_folder_id")

    return offline_folder_id

def get_object_list(token, drive_id, folder_id, query_file = False):
    object_dict = dict()
    url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/items/{folder_id}/children"
    data = send_request(url, token)

    if not data:
        raise Exception(f"failed to obtain subfolder id with {url}")

    if query_file:
        approver_name = ""
        uploader_name = ""
        for item in data["value"]:
            if "description" in item:
                description = item["description"]
                approver_name = parse_approver(description)
            uploader_name = item["createdBy"]["user"]["email"]
            object_dict[item["name"]] = { "id":item["id"], "download_url": item["@microsoft.graph.downloadUrl"], "uploader_name": uploader_name, "approver_name": approver_name}
    else:
        for item in data["value"]:
            object_dict[item["name"]] = item["id"]

    if len(object_dict.keys()) > 0:
        logging.info(f"Found the following objects {list(object_dict.keys())}")
    else:
        logging.info("The folder is empty. No objects are found")

    return object_dict

def download_file(file_name, download_url, destination, max_attempts=3, retry_delay=2):
    file_path = os.path.join(destination, file_name)

    for attempt in range(1, max_attempts + 1):
        try:
            response = requests.get(download_url)

            if response.status_code == 200:
                with open(file_path, "wb") as file:
                    file.write(response.content)
                if os.path.getsize(file_path) == 0:
                    logging.error(f"Downloaded file '{file_name}' is 0 bytes. Removing the file.")
                    safe_unlink(file_path)
                    return False
                else:
                    logging.info(f"Successfully downloaded '{file_name}' to '{destination}'.")
                    return True
            else:
                logging.error(f"Failed to download '{file_name}' to '{destination}' due to status code {response.status_code}, response {response.text}")

        except Exception as e:
            logging.error(f"Attempt {attempt}/{max_attempts} failed for '{file_name}': {e}")
            if attempt < max_attempts:
                logging.info(f"Retrying '{file_name}' in {retry_delay} seconds...")
                time.sleep(retry_delay)

    if os.path.exists(file_path):
        os.remove(file_path)
        logging.warning(f"Partially downloaded file '{file_path}' has been removed.")

    return False

def download(object_dict, destination):
    failed_list = []
    os.makedirs(destination, exist_ok=True)
    for file_name, item in object_dict.items():
        logging.info(f"Starting download for '{file_name}'...")

        success = download_file(file_name, item["download_url"], destination)

        if not success:
            failed_list.append(file_name)

    if failed_list:
        logging.error(f"\x1b[31;20mFailed to download the following files: {failed_list}\x1b[0m")
    else:
        logging.info("File download process has been finished")

    return failed_list

def clean_folder(folder_path):
    try:
        if not os.path.exists(folder_path):
            logging.warning(f"The folder '{folder_path}' does not exist.")
            return

        for file_name in os.listdir(folder_path):
            file_path = os.path.join(folder_path, file_name)

            if os.path.isfile(file_path):
                os.remove(file_path)
                logging.info(f"Deleted remaining files: {file_path}")
            else:
                logging.warning(f"Skipping non-file item: {file_path}")

            logging.info(f"All files in the folder '{folder_path}' have been cleaned.")
    except Exception as e:
        logging.error(f"An error occurred while cleaning the folder: {e}")

def parse_approver(description):
    match = re.search(r"Approver&#58;.*?([\w\.-]+@[\w\.-]+)", description)
    if match:
        return match.group(1).strip()
    return ""

def get_archived_folder_id(token, drive_id, raw_schema, raw_table):
    archived_folder_id = ""
    archived_path = f"offline_data_load/{raw_schema}/{raw_table}/archived"
    headers = {"Authorization": f"Bearer {token}"}
    check_url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/root:/{archived_path}"

    try:
        response = requests.get(check_url, headers=headers)

        if response.status_code == 200:
            data = response.json()
            archived_folder_id = data["id"]
            logging.info(f"Archived folder {archived_path} exists with ID: {archived_folder_id}")
        else:
            logging.error(f"Failed to find folder {archived_path}, please create a archived folder at offline_data_load/{raw_schema}/{raw_table}")
    except Exception as e:
        logging.error(f"\x1b[31;20mFailed to find an existing archived folder or create a new archived folder at offline_data_load/{raw_schema}/{raw_table} due to {e}\x1b[0m")
    return archived_folder_id

def achive_file(token, drive_id, file_list):
    raw_schema = ""
    raw_table = ""
    file_id = ""
    for file_name, item in file_list.items():
        file_id = item["id"]
        file_name_obj = Path(file_name)
        uploaded_file = file_name_obj.name
        file_item = uploaded_file.split('-')
        if file_item and len(file_item) == 3:
            raw_schema = file_item[0]
            file_path = file_item[1]
            regexp = r"^(.*)_\d{8}$"
            match = re.match(regexp, file_path)
            if match and len(match.groups()) == 1:
                raw_table = match.groups()[0]
            else:
                logging.error("Failed to parse the table name")

        if all([raw_schema, raw_table, file_id]):
            archived_folder_id = get_archived_folder_id(token, drive_id, raw_schema, raw_table)
            if archived_folder_id:
                move_file(token, file_name_obj, drive_id, file_id, archived_folder_id)

def move_file(token, file_name, drive_id, file_id, destination_id):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    move_url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/items/{file_id}"
    data = {
    "parentReference": {
        "id": destination_id
        }
    }
    response = requests.patch(move_url, headers=headers, json=data)
    if response.status_code == 200:
        logging.info(f"Archived {file_name}")
    else:
        logging.error(f"Failed to archive {file_name}")

def generate_email_body(email_fail_dict):
    html_template = ""
    for file_name, error in email_fail_dict.items():
        html_template += f"""<tr style="background-color: #f9f9f9;"><td style="border: 1px solid #ddd; padding: 8px;">{file_name}</td><td style="border: 1px solid #ddd; padding: 8px;">{error}</td></tr>"""
    return html_template

def send_email(email_fail_dict):
    EMAIL_LDAPBINDUSER = os.getenv('EMAIL_LDAPBINDUSER')
    EMAIL_LDAP_PWD = os.getenv('EMAIL_LDAP_PWD')
    port = os.getenv('EMAIL_PORT')
    smtp_server = os.getenv('EMAIL_SERVER')

    sender_email = EMAIL_LDAPBINDUSER + "@macquarie.com"
    # the receiver_emails will be change to CGM support team cogtechcgmdesd2@macquarie.com upon the finish of the testing from the test team.
    {{ if eq .Values.cluster_context.pipelineBranch "evn" }}
    receiver_emails = 'COGTechCGM&MacCapDataAlertsNon-Prod@macquarie.com'
    {{ else if eq .Values.cluster_context.pipelineBranch "evt" }}
    receiver_emails = 'COGTechCGM&MacCapDataAlertsPre-Prod@macquarie.com'
    {{ else }}
    receiver_emails = 'COGTechCGM&MacCapDataAlertsProd@macquarie.com'
    {{ end }}
    subject = "Notification: the Offline Upload Process Failed"

    with open("/home/pynonroot/html_content_odl.txt", 'r') as f:
        body = f.read()
    html_template = generate_email_body(email_fail_dict)
    new_body = body.replace("ISSUEPLACEHOLDER", html_template)
    msg = MIMEMultipart()
    msg['Subject'] = subject
    msg['From'] = sender_email
    msg['To'] = receiver_emails
    msg.attach(MIMEText(new_body, "html"))
    if smtp_server != "":
        try:
            server = smtplib.SMTP(smtp_server, int(port))
            server.starttls()
            server.login(sender_email, EMAIL_LDAP_PWD)
            for receiver in receiver_emails.split(';'):
                server.sendmail(sender_email, receiver, msg.as_string())
            server.quit()
        except Exception as ee:
            print(ee)
            try:
                server.quit() # pytype: disable=name-error
            except: # noqa: E722
                pass
            try:
                server = smtplib.SMTP('smtprelay.lb.macbank', 25)
                server.starttls()
                for receiver in receiver_emails.split(';'):
                    server.sendmail(sender_email, receiver, msg.as_string())
                server.quit()
            except Exception as ee2:
                logging.error(ee2)

def filter_file_list(file_list, failed_list):
    return {key:value for key, value in file_list.items() if key not in failed_list}

def main():
    aurora_username = os.getenv('AURORA_USERNAME')
    aurora_password = os.getenv('AURORA_PASSWORD')
    aurora_endpoint = os.getenv('AURORA_ENDPOINT')
    aurora_port = os.getenv('AURORA_PORT')
    aurora_dbname = os.getenv('AURORA_DBNAME')
    LDAPBINDUSER = os.getenv('LDAPBINDUSER')
    LDAP_PWD = os.getenv('LDAP_PWD')
    CLIENT_ID = os.getenv('CLIENT_ID')
    CLIENT_SECRET = os.getenv('CLIENT_SECRET')
    TENANT_ID = os.getenv('TENANT_ID')
    SITE_PATH = os.getenv('SITE_PATH')

    SHAREPOINT_DOMAIN = "macquariegroup.sharepoint.com"
    aurora_conn = None
    iteration = 0
    counts_per_conn = 200
    path = './to_be_processed/'
    local = './offline_data'
    email = "chaithanya.kumar@macquarie.com"

    while True:
        dt_epoch = datetime.now().timestamp()
        os.utime('/home/pynonroot/lastproctime.txt', (dt_epoch, dt_epoch))

        under_maintenance = is_postgres_maint()
        if under_maintenance:
            time.sleep(60)
            continue

        if iteration % counts_per_conn == 0:
            aurora_conn = None
            attempts = 0
            while attempts < 3:
                try:
                    aurora_conn = create_postgres_conn(build_connection_str(username=aurora_username, password=aurora_password, host=aurora_endpoint, port=aurora_port, dbname=aurora_dbname))
                    break
                except Exception:
                    attempts += 1
                    time.sleep(10)
                    logging.error("Connection failed, retrying")
        logging.info("starting...")

        email_fail_dict = {}
        uploaded_file = None
        try:
            if aurora_conn is not None:
                clean_folder(local)
                clean_folder(path)
                token = get_session_token(TENANT_ID, CLIENT_ID, CLIENT_SECRET)
                logging.info("get session")
                drive_id = get_drive_list(token, SHAREPOINT_DOMAIN, SITE_PATH)
                offline_folder_id = get_offline_folder(token, drive_id)
                schema_folder = get_object_list(token, drive_id, offline_folder_id)
                to_be_processed_folder_id = schema_folder['to_be_processed']
                file_list = get_object_list(token, drive_id, to_be_processed_folder_id, True)
                failed_list = download(file_list, 'to_be_processed')
                if len(failed_list) > 0:
                    logging.error(f"\x1b[31;20mFailed to download the following files: {failed_list}\x1b[0m")
                    email_fail_dict["failed_download"] = f"Failed to download the following files: {failed_list}"
                else:
                    logging.info("No failed downloads were found")
                file_list = filter_file_list(file_list, failed_list)
                achive_file(token, drive_id, file_list)
                local_files_list = get_file_list(path)
                if len(local_files_list) == 0:
                    logging.info("No file is uploaded")
                else:
                    os.environ['TMPPROX'] = os.getenv('HTTP_PROXY') # noqa: WPS414
                    os.environ['HTTPS_PROXY'], os.environ['HTTP_PROXY'], os.environ['http_proxy'], os.environ['https_proxy'] = '','','','' # noqa: WPS414
                    for uploaded_file in local_files_list:
                        try:
                            approver_name = ""
                            if uploaded_file.name in file_list:
                                approver_name = file_list[uploaded_file.name]['approver_name']
                            raw_schema, raw_table, file_path, file_name, file_ext, file_stem, log_id = initialise_file(aurora_conn, uploaded_file, approver_name)
                            if pre_check(uploaded_file):
                                if all([raw_schema, raw_table, file_path, file_name, file_ext, file_stem, log_id]):
                                    process_file(aurora_conn, local, uploaded_file, raw_schema, raw_table, file_path, file_name, file_ext, file_stem, email, LDAPBINDUSER, LDAP_PWD, log_id)
                                else:
                                    logging.error(f"\x1b[31;20mInvalid file: Fail to parse the file name {str(uploaded_file)}. \x1b[0m")
                                    email_fail_dict[uploaded_file.name] = "Fail to parse the file name"
                            else:
                                logging.error(f"\x1b[31;20mInvalid file name {str(uploaded_file)}. \x1b[0m")
                                email_fail_dict[uploaded_file.name] = "Invalid file name"
                                update_status(aurora_conn, "data_file_rejected", log_id)
                                safe_unlink(uploaded_file)
                        except Exception as e:
                            logging.error(f"\x1b[31;20mFailed to process {str(uploaded_file)} due to error: {str(e)} Skipping.. \x1b[0m")
                            email_fail_dict[uploaded_file.name] = f"Failed to process due to error {str(e)}"
                            # continue
                    os.environ['HTTPS_PROXY'], os.environ['HTTP_PROXY'], os.environ['http_proxy'], os.environ['https_proxy'] = os.environ['TMPPROX'],os.environ['TMPPROX'],os.environ['TMPPROX'],os.environ['TMPPROX'] # noqa: WPS414
                logging.info("Finished offline upload process")
        except Exception as e:
            logging.error(f"\x1b[31;20mInternal Error: {str(e)}. Please contact the tech team\x1b[0m")
            if uploaded_file:
                email_fail_dict[uploaded_file.name] = f"Internal Error {str(e)}"
        try:
            if len(email_fail_dict.keys()) > 0:
                logging.error(f"email_fail_dict: {email_fail_dict}")
                send_email(email_fail_dict)
                logging.info("send notification email for identified failed file.")
        except Exception as e:
            logging.error(f"Failed to send the notification email due to {e}")
            
        iteration += 1
        if iteration >= counts_per_conn:
            iteration = 0
        time.sleep(60)

if __name__ == '__main__':
    main()
