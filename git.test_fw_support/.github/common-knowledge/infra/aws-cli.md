# AWS CLI on the workstation

## `aws s3 cp` / `sync` fails with a TLS error while `aws s3 ls` works

- On the Mac workstation, `aws s3 cp` and `aws s3 sync` fail with `AWS_IO_TLS_ERROR_NEGOTIATION_FAILURE: TLS (SSL) negotiation failed`, while `aws s3 ls` on the same bucket with the same credentials works. Not a permissions problem: the transfer commands use the AWS CRT client, which does not trust the corporate proxy CA, whereas `ls` uses the classic botocore stack that does.
  Fix: `aws configure set default.s3.preferred_transfer_client classic` (writes `s3 = preferred_transfer_client = classic` under `[default]` in `~/.aws/config`). Single-file fallback: `aws s3api get-object --bucket <bucket> --key <key> <file>`.
  Evidence: user run 2026-10-20: `aws s3 cp s3://quasar-datalake-evns-s3-2-1213bbfd7024/FIT/chai_dev/ . --recursive` failed with the error above; after setting the classic client the same command downloaded `FIT/chai_dev/test`. Same copy from the EKS pod worked throughout.
  Applies to: Mac workstation behind the corporate proxy, AWS CLI v2
  Verified: 2026-10-20
