# Infra logging

## fluent-bit (evn)

- DaemonSet `auth/fluent-bit` runs on every node (3 of 3, empty nodeSelector), image `quasar.dataeks.evn.ecr/fluent-bit:0.0.6`, chart `fluent-bit-0.21.4`, app version 2.2.0. Input `tail` on `/var/log/containers/*.log` with an Exclude_Path list that does not exclude ops-api; also systemd (containerd, kubelet) and aws-routed-eni logs.
  Evidence: jumpbox `kubectl -n auth get ds fluent-bit` and pod output, 2026-10-14 01:23Z and 01:25Z; ops-api pod on `ip-10-164-220-7`, which has pod `fluent-bit-88zsz`.
  Applies to: evn
  Verified: 2026-10-14
- Two outputs: Splunk HEC (`Match *`, port 8088, index `cgm-quasar-nonprod`, sourcetype `cgmdplatsydnonraw`, source `cgmdplatsydnon-FluentBit`; host and HEC credential come from env vars) and S3 (`Match kube.*`, bucket from env `S3_BUCKET` = `quasar-datalake-evns-s3-2-1213bbfd7024`, key `/eks_pod_logs/${HOSTNAME}/$TAG-%Y%m%d%H%M%S-$UUID`, upload_timeout 25m). So pod log history is in Splunk and S3. ops-api webhook denials: `index=cgm-quasar-nonprod "validatePodImage denied"`.
  Evidence: ConfigMap `auth/fluent-bit` and DaemonSet env, jumpbox 2026-10-14 01:25Z; Splunk search results pasted by the user, 2026-10-14.
  Applies to: evn
  Verified: 2026-10-14
- `cgmde.everest-helm-apps` has no fluent-bit or pod-log shipping config; the deployed config lives outside the readable repos. Read it from the cluster.
  Evidence: `git grep -il -E 'fluent-?bit|cloudwatch|container-insights|amazon-cloudwatch|log_group|logGroup' origin/non` (`b40b181aee`): no shipping config.
  Applies to: `cgmde.everest-helm-apps` `origin/non` `b40b181aee`
  Verified: 2026-10-14

## EKS audit log (evn)

- The cluster audit log is in CloudWatch log group `/aws/eks/quasar_dataeks_evn_eks_11/cluster`, streams `kube-apiserver-audit-*`. The jumpbox role cannot read it (see `access.md`).
  Evidence: `describe-log-streams` on the jumpbox, 2026-10-14 01:23Z.
  Applies to: evn
  Verified: 2026-10-14

## kubectl logs window

- `kubectl logs` only shows the current pod. A replaced pod (new ReplicaSet pod) is gone; `--previous` covers container restarts only. A count from live logs covers only the current pod's start time onwards.
  Evidence: jumpbox 2026-10-14: pod `ops-api-deployment-56887f75fc-78pz9`, 0 restarts, age 17m; `--previous` gave "previous terminated container \"ops-api\" ... not found"; a denial seen in the Argo archive was missing from the live logs.
  Applies to: evn
  Verified: 2026-10-14
