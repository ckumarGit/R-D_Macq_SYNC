from flask import Flask, render_template_string, send_file, request
import boto3
import os

app = Flask(__name__)

# Initialize S3 client
s3_client = boto3.client('s3')

# S3 bucket and prefix
bucket_name = 'quasar-datalake-evns-s3-2-1213bbfd7024'
prefix = 'landing/filesrvrdata/ckuma2/from_ui/'

@app.route('/')
def list_files():
    # List files in the specified S3 path
    response = s3_client.list_objects_v2(Bucket=bucket_name, Prefix=prefix)
    files = [content['Key'] for content in response.get('Contents', [])]

    # Generate HTML to display file links
    html = '<h1>Files in S3</h1><ul>'
    for file in files:
        html += f'<li><a href="/download?file={file}">{file}</a></li>'
    html += '</ul>'
    return render_template_string(html)

@app.route('/download')
def download_file():
    file_key = request.args.get('file')
    if not file_key:
        return "File not specified", 400

    # Download the file from S3
    file_name = os.path.basename(file_key)
    s3_client.download_file(bucket_name, file_key, file_name)

    # Display the file content
    with open(file_name, 'r') as file:
        content = file.read()

    # Clean up the downloaded file
    os.remove(file_name)

    return render_template_string('<pre>{{ content }}</pre>', content=content)

if __name__ == '__main__':
    app.run(host="0.0.0.0", port=80)
