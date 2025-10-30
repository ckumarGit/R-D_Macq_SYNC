import os
import shutil
import requests
import base64

def upload_files(directory, url, username, password, processed_directory, failed_directory):
    # Encode the username and password
    credentials = f'{username}:{password}'
    encoded_credentials = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')
    headers = {
        'Authorization': f'Basic {encoded_credentials}'
    }

    for filename in os.listdir(directory):
        if filename == '.DS_Store':
            continue
        file_path = os.path.join(directory, filename)
        if os.path.isfile(file_path):  # Ensure it's a file and not a directory
            print(f'Uploading {filename}')
            files=[
                ('dataFile',(filename,open(file_path,'rb'),'application/octet-stream'))
            ]
            payload={}
            response = requests.request("POST", url, headers=headers, data=payload, files=files)
            if response.status_code == 200:
                print(f'Successfully uploaded {filename}')
                processed_path = os.path.join(processed_directory, filename)
                shutil.move(file_path, processed_path)
            else:
                print(f'Failed to upload {filename}, status code: {response.status_code}')
                failed_path = os.path.join(failed_directory, filename)
                shutil.move(file_path, failed_path)

if __name__ == "__main__":
    directory = '/Users/rbalan/Documents/dev/source_system/mtsddo/preprod/samples/20241129/'
    processed_directory = '/Users/rbalan/Documents/dev/source_system/mtsddo/preprod/samples/20241129/processed/'
    failed_directory = '/Users/rbalan/Documents/dev/source_system/mtsddo/preprod/samples/20241129/failed/'
    url = 'https://platapi.evt.dataeks.syd.quasar.s1.macquarie.com:443/src_mts_deals_raw/trade/file'
    username = 'rbalan'
    password = ''
    upload_files(directory, url, username, password, processed_directory, failed_directory)