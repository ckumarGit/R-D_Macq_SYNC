import os
import requests
import logging
import boto3
from msal import ConfidentialClientApplication
from datetime import datetime

logging.basicConfig(
    format="%(asctime)s %(levelname)-8s %(message)s",
    level=logging.INFO,
    datefmt="%Y-%m-%d %H:%M:%S",
)

# SharePoint Configuration (from Robot Framework config)
SHAREPOINT_DOMAIN = "macquariegroup.sharepoint.com"
SITE_PATH = "/sites/COG-CGMEverestPlatformDev"
DEFAULT_DRIVE = "Document Library"
FOLDER_PATH = "offline_data_load/src_testset_runner_raw/trade_offline"

# S3 Configuration (from Robot Framework offline_config.robot)
S3_SOURCE_BUCKET = "quasar-datalake-evns-s3-2-1213bbfd7024"
S3_SOURCE_PATH = "temp/offline-test/"
S3_TEST_FILENAME = "trade_20230209.csv"  # From config: ${s3_test_filename}


def download_file_from_s3(s3_filename, local_download_path="./"):
    """
    Download file from S3 source location using configuration from Robot Framework.

    Args:
        s3_filename: The filename to download from S3
        local_download_path: Local directory to save the file (default: current directory)

    Returns:
        Dictionary with download results
    """
    # Ensure local directory exists
    os.makedirs(local_download_path, exist_ok=True)

    # Construct S3 key and local file path
    s3_key = f"{S3_SOURCE_PATH}{s3_filename}"
    local_file_path = os.path.join(local_download_path, s3_filename)

    logging.info(f"Downloading from s3://{S3_SOURCE_BUCKET}/{s3_key}")
    logging.info(f"Local destination: {local_file_path}")

    download_start = datetime.now()

    try:
        # Initialize boto3 S3 client
        s3_client = boto3.client('s3')

        # Download file
        s3_client.download_file(S3_SOURCE_BUCKET, s3_key, local_file_path)

        download_end = datetime.now()
        download_time = (download_end - download_start).total_seconds()

        # Get file size
        file_size = os.path.getsize(local_file_path)

        download_result = {
            'filename': s3_filename,
            'local_path': local_file_path,
            's3_bucket': S3_SOURCE_BUCKET,
            's3_key': s3_key,
            'size': file_size,
            'download_time': download_time,
            'timestamp': download_end.isoformat()
        }

        logging.info(f"S3 download successful: {file_size} bytes in {download_time:.2f} seconds")
        return download_result

    except Exception as e:
        logging.error(f"S3 download failed: {str(e)}")
        raise


def list_s3_files(prefix=""):
    """
    List files in S3 source location to verify what's available.

    Args:
        prefix: S3 prefix to filter files (optional)

    Returns:
        List of file metadata dictionaries
    """
    full_prefix = f"{S3_SOURCE_PATH}{prefix}"

    logging.info(f"Listing S3 files: s3://{S3_SOURCE_BUCKET}/{full_prefix}")

    try:
        s3_client = boto3.client('s3')

        response = s3_client.list_objects_v2(
            Bucket=S3_SOURCE_BUCKET,
            Prefix=full_prefix
        )

        files = response.get('Contents', [])

        file_list = []
        for obj in files:
            file_info = {
                'filename': os.path.basename(obj['Key']),
                'key': obj['Key'],
                'size': obj['Size'],
                'last_modified': obj['LastModified'].isoformat(),
                'bucket': S3_SOURCE_BUCKET
            }
            file_list.append(file_info)

        logging.info(f"Found {len(file_list)} files in S3:")
        for file_info in file_list:
            logging.info(f"  - {file_info['filename']} ({file_info['size']} bytes, {file_info['last_modified']})")

        return file_list

    except Exception as e:
        logging.error(f"S3 list files failed: {str(e)}")
        raise


def get_session_token(tenant_id, client_id, client_secret):
    authority = f"https://login.microsoftonline.com/{tenant_id}"
    scopes = ["https://graph.microsoft.com/.default"]
    app = ConfidentialClientApplication(
        client_id=client_id,
        client_credential=client_secret,
        authority=authority,
    )
    token_response = app.acquire_token_for_client(scopes=scopes)
    if not token_response or "access_token" not in token_response:
        raise Exception("Failed to acquire access token")
    return token_response["access_token"]

def send_request(url, token, method="GET", files=None, data=None, headers=None, json=None):
    if headers is None:
        headers = {}
    headers["Authorization"] = f"Bearer {token}"
    if method == "GET":
        response = requests.get(url, headers=headers)
    elif method == "PUT":
        response = requests.put(url, headers=headers, data=data)
    elif method == "POST":
        response = requests.post(url, headers=headers, files=files, json=json)
    else:
        raise Exception(f"Unsupported HTTP method: {method}")
    if not response.ok:
        raise Exception(f"HTTP {response.status_code}: {response.text}")
    return response

def get_drive_id(token):
    site_req_url = f"https://graph.microsoft.com/v1.0/sites/{SHAREPOINT_DOMAIN}:{SITE_PATH}"
    site_data = send_request(site_req_url, token).json()
    site_id = site_data.get("id")
    if not site_id:
        raise Exception("Site ID not found")
    drive_req_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/drives"
    drive_data = send_request(drive_req_url, token).json()
    for drive in drive_data["value"]:
        if drive["name"] == DEFAULT_DRIVE:
            return drive["id"]
    raise Exception("Drive ID not found")

def get_folder_id(token, drive_id, folder_path):
    # Traverse the folder path to get the folder id
    path_parts = folder_path.strip("/").split("/")
    parent_id = "root"
    for part in path_parts:
        url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/items/{parent_id}/children"
        data = send_request(url, token).json()
        found = False
        for item in data["value"]:
            logging.info(f"part: {part}, item: {item['name']}")
            if item["name"] == part:
                logging.info(f"Found folder: {part} with ID: {item['id']}")
                parent_id = item["id"]
                found = True
                break
        if not found:
            raise Exception(f"Folder '{part}' not found in SharePoint path '{folder_path}'")
    return parent_id

def upload_file_to_sharepoint(local_file_path, file_name, token, drive_id, folder_id):
    upload_url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/items/{folder_id}:/{file_name}:/content"
    with open(local_file_path, "rb") as f:
        file_content = f.read()
    response = send_request(upload_url, token, method="PUT", data=file_content)
    logging.info(f"Uploaded '{file_name}' to SharePoint folder.")
    return response.json()

def download_file_from_sharepoint(token, drive_id, folder_id, file_name, download_path):
    url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/items/{folder_id}/children"
    data = send_request(url, token).json()
    file_id = None
    download_url = None
    for item in data["value"]:
        if item["name"] == file_name:
            file_id = item["id"]
            download_url = item["@microsoft.graph.downloadUrl"]
            break
    if not download_url:
        raise Exception(f"File '{file_name}' not found in SharePoint folder.")
    response = requests.get(download_url)
    if response.status_code == 200:
        with open(download_path, "wb") as f:
            f.write(response.content)
        logging.info(f"Downloaded '{file_name}' to '{download_path}'.")
    else:
        raise Exception(f"Failed to download file: {response.text}")

def main():
    # Set these variables as needed
    TENANT_ID = os.getenv("TENANT_ID") #568a5434-7d3f-4714-b824-fe722e2748c0
    CLIENT_ID = os.getenv("CLIENT_ID") #208b6234-cae9-4d2d-b4f4-37bec612a03f
    CLIENT_SECRET = os.getenv("CLIENT_SECRET") #Pdd8Q~OeBKhiB2PfxbuYeE~asZ_TxGL0JdNzPcab
    LOCAL_DIR = "./"

    # Use the configured test filename from Robot Framework config
    FILE_NAME = S3_TEST_FILENAME  # trade_20230209.csv

    logging.info("=== Starting E2E S3→SharePoint workflow ===")

    # Step 1: List available S3 files
    logging.info("Step 1: Listing available S3 files")
    try:
        available_files = list_s3_files()
        if not available_files:
            logging.warning("No files found in S3 source location")
            return

        # Check if our target file is available
        target_file_found = any(f['filename'] == FILE_NAME for f in available_files)
        if not target_file_found:
            logging.warning(f"Target file '{FILE_NAME}' not found in S3. Available files:")
            for f in available_files:
                logging.info(f"  - {f['filename']}")
            logging.info("Proceeding with first available file for demo...")
            FILE_NAME = available_files[0]['filename']

    except Exception as e:
        logging.error(f"Failed to list S3 files: {e}")
        return

    # Step 2: Download file from S3
    logging.info(f"Step 2: Downloading '{FILE_NAME}' from S3")
    try:
        download_result = download_file_from_s3(FILE_NAME, LOCAL_DIR)
        local_file_path = download_result['local_path']
        logging.info(f"S3 download completed: {download_result['size']} bytes in {download_result['download_time']:.2f}s")

    except Exception as e:
        logging.error(f"S3 download failed: {e}")
        return

    # Step 3: Authenticate with SharePoint
    logging.info("Step 3: Authenticating with SharePoint")
    try:
        token = get_session_token(TENANT_ID, CLIENT_ID, CLIENT_SECRET)
        drive_id = get_drive_id(token)
        folder_id = get_folder_id(token, drive_id, FOLDER_PATH)
        logging.info("SharePoint authentication and folder resolution successful")

    except Exception as e:
        logging.error(f"SharePoint authentication failed: {e}")
        return

    # Step 4: Upload file to SharePoint
    logging.info(f"Step 4: Uploading '{FILE_NAME}' to SharePoint")
    upload_start = datetime.now()
    try:
        upload_result = upload_file_to_sharepoint(local_file_path, FILE_NAME, token, drive_id, folder_id)
        upload_end = datetime.now()
        upload_time = (upload_end - upload_start).total_seconds()
        logging.info(f"SharePoint upload completed in {upload_time:.2f} seconds")
        logging.info(f"SharePoint File ID: {upload_result.get('id', 'N/A')}")

    except Exception as e:
        logging.error(f"SharePoint upload failed: {e}")
        return

    # Step 5: Verify upload by downloading back (optional demo)
    download_target_path = os.path.join(LOCAL_DIR, f"downloaded_{FILE_NAME}")
    logging.info(f"Step 5: Verifying upload by downloading back to '{download_target_path}'")
    try:
        download_file_from_sharepoint(token, drive_id, folder_id, FILE_NAME, download_target_path)

        # Compare file sizes
        original_size = os.path.getsize(local_file_path)
        downloaded_size = os.path.getsize(download_target_path)

        if original_size == downloaded_size:
            logging.info(f"✅ Upload verification successful: {original_size} bytes match")
        else:
            logging.warning(f"❌ Size mismatch: original={original_size}, downloaded={downloaded_size}")

    except Exception as e:
        logging.warning(f"Upload verification failed (upload may still be successful): {e}")

    logging.info("=== E2E S3→SharePoint workflow completed ===")

if __name__ == "__main__":
    main()
