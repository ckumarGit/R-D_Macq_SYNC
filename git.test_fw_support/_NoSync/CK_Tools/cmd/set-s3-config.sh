# Make the AWS CLI use the classic S3 transfer client.
# Commands used:
#   aws configure set default.s3.preferred_transfer_client classic   # set it in ~/.aws/config

aws configure set default.s3.preferred_transfer_client classic
