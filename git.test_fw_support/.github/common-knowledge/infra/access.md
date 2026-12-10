# Infra access

## evn jumpbox role `syd.quasar.dataeks.evn.142.jumpbox`

- CloudWatch Logs reads on the EKS cluster log group `/aws/eks/quasar_dataeks_evn_eks_11/cluster` are denied: `logs:StartQuery`, `logs:FilterLogEvents` and `logs:GetLogEvents` (on the `kube-apiserver-audit-*` streams). `logs:DescribeLogGroups` and `describe-log-streams` work. So the EKS audit log exists but cannot be read from the jumpbox.
  Evidence: AccessDeniedException pasted by the user from the jumpbox: StartQuery 2026-10-14 00:42Z; FilterLogEvents 00:59Z and 01:21Z ("no identity-based policy allows the logs:FilterLogEvents action"); GetLogEvents 01:23Z. Subscription filters `[]` and export tasks `[]` in the same run.
  Applies to: evn, account 842602630922, ap-southeast-2
  Verified: 2026-10-14
- `s3:ListBucket` is denied on the fluent-bit pod-log bucket `quasar-datalake-evns-s3-2-1213bbfd7024` (top level and `eks_pod_logs/`). `GetObject` was not tried.
  Evidence: `aws s3 ls` on the jumpbox, 2026-10-14 01:25Z: AccessDenied on ListObjectsV2 ("no identity-based policy allows the s3:ListBucket action").
  Applies to: evn
  Verified: 2026-10-14
- `iam:SimulatePrincipalPolicy` is denied on the role itself, so its permissions can only be found by trying calls. Attached policies include `core-bootstrap-prod-global-iam-GlobalReadOnlyPolicy-5B7ZX7C0SHTI`.
  Evidence: jumpbox discovery run, 2026-10-14 01:23Z.
  Applies to: evn
  Verified: 2026-10-14

## evn pod app role `syd.quasar.dataeks.evn..approle`

- Credentials are obtained in the pod with `aws sts assume-role-with-web-identity` using the service-account token `/var/run/secrets/eks.amazonaws.com/serviceaccount/token` (up to 43200s). With them, list, get, put and delete all work under `s3://quasar-datalake-evns-s3-2-1213bbfd7024/FIT/chai_dev/`, both in the pod and from the workstation. Contrast: the jumpbox role is denied `s3:ListBucket` on the same bucket.
  Evidence: user runs 2026-10-20: delete and upload of `FIT/chai_dev/test` from the pod; `aws s3 ls .../FIT/` and download of `FIT/chai_dev/test` from the workstation using the same session credentials.
  Applies to: evn, account 842602630922, ap-southeast-2
  Verified: 2026-10-20

## Claude coder SSO role in the agent container

- `AWSReservedSSO_non-ClaudeCoders_c036e13aea708b3b` is denied `logs:DescribeLogGroups` and `eks:DescribeCluster`, and the container has no `kubectl`. Cluster and log reads must run on the jumpbox.
  Evidence: agent runs 2026-10-14 00:13Z: AccessDeniedException on `aws logs describe-log-groups --region ap-southeast-2` and `aws eks describe-cluster --name quasar_dataeks_evn_eks_11`; `which kubectl aws` found only `/opt/venv/bin/aws`.
  Applies to: agent container, account 842602630922
  Verified: 2026-10-14
- The same role is denied `ecr:DescribeImages`, so ECR tag and push-time checks must run on the jumpbox, where they work.
  Evidence: agent run 2026-10-21: AccessDeniedException on `aws ecr describe-images` for `quasar.dataeks.evn.ecr/{ma,manual-adjustments,superset,marquez-web}`; the same command worked on the jumpbox the same day.
  Applies to: agent container, account 842602630922
  Verified: 2026-10-21

## evn jumpbox host network

- Inbound to the jumpbox host is blocked for ad-hoc ports: `kubectl port-forward --address 0.0.0.0 ... 3000:3000` on the jumpbox could not be opened as `http://10.164.218.198:3000` from the user's browser. Port 22 is also not reachable from the agent container. To see a pod in the browser, use the Service-label method in [image-testing.md](image-testing.md) or a tunnel from the laptop.
  Evidence: user 2026-10-22 00:03Z ("nothing is loading"); agent container 2026-10-22: `curl http://10.164.218.198:3000/` timed out after 8 s, `/dev/tcp/10.164.218.198/22` not reachable.
  Applies to: evn jumpbox `10.164.218.198`
  Verified: 2026-10-22
