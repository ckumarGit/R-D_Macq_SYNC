import os
import requests
import logging
from msal import ConfidentialClientApplication

logging.basicConfig(
    format="%(asctime)s %(levelname)-8s %(message)s",
    level=logging.INFO,
    datefmt="%Y-%m-%d %H:%M:%S",
)

SHAREPOINT_DOMAIN = "macquariegroup.sharepoint.com"
SITE_PATH = "/sites/COG-CGMEverestPlatformDev"
DEFAULT_DRIVE = "Document Library"
# FOLDER_PATH = "offline_data_load/src_saf_melodi_offline_raw/trade/test"
FOLDER_PATH = "offline_data_load/src_testset_runner_raw/trade_offline"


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

def get_file_metadata_children(token, drive_id, folder_id, file_name):
    """Get file metadata using /children API (basic metadata)."""
    url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/items/{folder_id}/children"
    data = send_request(url, token).json()
    for item in data["value"]:
        if item["name"] == file_name:
            return item
    raise Exception(f"File '{file_name}' not found in SharePoint folder.")

def get_file_metadata_listitem(token, drive_id, folder_path, file_name):
    """Get file metadata using /listItem/fields API (SharePoint custom fields)."""
    # Compose the full path for the file, relative to root
    # e.g. offline_data_load/src_testset_runner_raw/trade_offline/FILE_NAME
    from urllib.parse import quote
    file_path = f"{folder_path.strip('/')}/{file_name}"
    encoded_path = quote(file_path)
    url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/root:/{encoded_path}:/listItem/fields"
    response = send_request(url, token)
    return response.json()

def download_file_from_sharepoint(token, drive_id, folder_id, file_name, download_path):
    # Get file_id and downloadUrl from /children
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

def delete_file_from_sharepoint(token, drive_id, folder_id, file_name):
    # Find file id
    url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/items/{folder_id}/children"
    data = send_request(url, token).json()
    file_id = None
    for item in data["value"]:
        if item["name"] == file_name:
            file_id = item["id"]
            break
    if not file_id:
        raise Exception(f"File '{file_name}' not found in SharePoint folder.")
    delete_url = f"https://graph.microsoft.com/v1.0/drives/{drive_id}/items/{file_id}"
    response = requests.delete(delete_url, headers={"Authorization": f"Bearer {token}"})
    if response.status_code == 204:
        logging.info(f"Deleted '{file_name}' from SharePoint folder.")
    else:
        raise Exception(f"Failed to delete file: {response.status_code} {response.text}")

def main():
    # Set these variables as needed
    TENANT_ID = os.getenv("TENANT_ID")
    CLIENT_ID = os.getenv("CLIENT_ID")
    CLIENT_SECRET = os.getenv("CLIENT_SECRET")
    LOCAL_DIR = "./"
    FILE_NAME = "trade_offline_20230209.csv"  # Change as needed

    local_file_path = os.path.join(LOCAL_DIR, FILE_NAME)
    download_target_path = os.path.join(LOCAL_DIR, f"downloaded_{FILE_NAME}")

    # Authenticate and get drive/folder IDs
    token = get_session_token(TENANT_ID, CLIENT_ID, CLIENT_SECRET)
    drive_id = get_drive_id(token)
    folder_id = get_folder_id(token, drive_id, FOLDER_PATH)

    # 1. Upload the file
    upload_file_to_sharepoint(local_file_path, FILE_NAME, token, drive_id, folder_id)

    # 2. Download and save metadata using /children
    meta_children = get_file_metadata_children(token, drive_id, folder_id, FILE_NAME)
    meta_children_path = os.path.join(LOCAL_DIR, f"{FILE_NAME}.children_metadata.json")
    import json
    with open(meta_children_path, "w") as f:
        json.dump(meta_children, f, indent=2)

    # 3. Download and save metadata using /listItem/fields
    meta_listitem = get_file_metadata_listitem(token, drive_id, FOLDER_PATH, FILE_NAME)
    meta_listitem_path = os.path.join(LOCAL_DIR, f"{FILE_NAME}.listitem_metadata.json")
    with open(meta_listitem_path, "w") as f:
        json.dump(meta_listitem, f, indent=2)

    # 4. Download the file
    download_file_from_sharepoint(token, drive_id, folder_id, FILE_NAME, download_target_path)

    # 5. Wait 30 seconds before deleting the uploaded file
    import time
    logging.info("Waiting 30 seconds before deleting the uploaded file from SharePoint...")
    time.sleep(30)
    delete_file_from_sharepoint(token, drive_id, folder_id, FILE_NAME)

if __name__ == "__main__":
    main()