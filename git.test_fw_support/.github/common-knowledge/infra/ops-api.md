# ops-api pod-image webhook (`podimage.validator.ops-api.argocd`)

Code: `cgmde.everest-dockerfiles` `opsapi/ops_api_docker.go`. Deployment and webhook: `cgmde.everest-helm-apps` `ops-api/`.

## Logging behaviour

- ops-api logs `AdmissionReview ... Kind=Pod` (received) before the pod-image script runs, and a `validatePodImage allowed|denied` line after it. A received line with no decision near the end of the log may just not be written yet (webhook timeout 30s).
  Evidence: `_NoSync/CK_Tools/bash_quick_scripts/alv/alv_pod_admission_report.sh:76-77`; ops-api logs to stdout (`opsapi/ops_api_docker.go:66`, `log.New(os.Stdout, "", log.Ldate|log.Ltime)`).
  Applies to: `cgmde.everest-dockerfiles` `origin/master` `2f031831`, evn
  Verified: 2026-10-14
- Some requests are allowed with no log line: UPDATE that adds no new image (`ops_api_docker.go:515-536`), CREATE with no container images (`:534`), and any operation other than CREATE or UPDATE (`:505`).
  Evidence: `ops_api_docker.go` lines 480-590 read at `origin/master` `2f031831`; recorded in `alv_pod_admission_report.sh:92-96`.
  Applies to: `cgmde.everest-dockerfiles` `origin/master` `2f031831`
  Verified: 2026-10-14

## Recipes

- How many pods did the pod-image webhook check and deny in evn (live logs)? Run the read-only report on the jumpbox with the evn kube context. It reads the live webhook scope and ALV, sorts every ops-api log line into received, allowed, denied, errorhere and disabled, pairs each received with a decision, and prints a balance check. The window is the current ops-api pod only.
  Evidence: `_NoSync/CK_Tools/bash_quick_scripts/alv/alv_pod_admission_report.sh` (header lines 1-6, summary 130-157); the user ran it on the jumpbox on 2026-10-14 01:11Z and the summary printed `Balance check 0`.
  Applies to: evn
  Verified: 2026-10-14

```bash
bash alv_pod_admission_report.sh    # outputs under /tmp/wk (WORKDIR, NS, STATE_LOOKUPS overridable)
```
