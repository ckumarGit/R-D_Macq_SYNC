# CGMDATAP-6131 - Pod image ALV enforcement (evn)

Status: **Goal 1 done.** Deployed to evn and tested by the user (confirmed 2026-10-13). Goal 2 not started.
Facts below were re-verified on 2026-10-13 against HA `origin/non` `9ec821cb00` and DF `origin/master` `1eb1366a`, unless marked otherwise.
Repos: HA = `/workspace/cgmde.everest-helm-apps` (branch `non` deploys to evn), DF = `/workspace/cgmde.everest-dockerfiles` (branch `master` builds images).
Files in this folder: `alv-maintain-overview.drawio` and `alv-maintain-pod-check-detail.drawio`, the Confluence diagrams for "Walkthrough Controlled POD Creation" > "Maintain ALV" (verified against HA `9ec821cb00`, DF `1eb1366a`).

## 1. Goal

- **Goal 1:** stop pods in evn from running images below a minimum version, however the pod is created (jumpbox `kubectl apply`, Argo, Deployments).
- **Goal 2 (not done):** before raising a minimum, find every use of the old image and test the new one against them. See section 9.

## 2. What is live (final design)

**ALV** (Allowed Latest Version) = map of image name to minimum `X.Y.Z`. The name is the part after the last `/`.

| Piece | Where | Behaviour |
|---|---|---|
| ALV source of truth | HA `ops-api/values.yaml` `alv:` (38 entries) | Edit here only. Versions are quoted strings. |
| ALV file | HA `ops-api/templates/cm.yaml:210-216` -> `ops-api-cm` key `alv.txt` (evn only), mounted at `/alv.txt` with `subPath` | One `name:version` per line. |
| Check script | HA `ops-api/templates/ops-api-validate-pod-image.yaml` (ConfigMap `ops-api-validate-pod-image`, evn only) -> `/validate_pod_image.sh` | Exit 0 = allow, 1 = deny (reasons on stdout), 2 = cannot decide. |
| Go handler | DF `opsapi/ops_api_docker.go` `validatePodImage` (`:498-578`), route `/validatepodimage` (`:1704`), toggle `IS_PODIMAGECHECK_ENABLED` | Checks containers, initContainers and ephemeralContainers. On UPDATE, only images new to the pod are checked. 25 s timeout. Exit 2, timeouts and decode errors all allow, with an `ERRORHERE validatePodImage` log line. |
| Webhook | HA `ops-api/templates/validatingwebhook/valwebhookconf.yaml`, second entry `podimage.validator.ops-api.argocd` in VWC `argo-wf-validating-webhook` | `pods` CREATE/UPDATE and `pods/ephemeralcontainers` UPDATE, every namespace except `kube-system`, `kube-public` and `kube-node-lease`. Pods labelled `app: ops-api` are exempt. **`failurePolicy: Fail`**, timeout 30 s. |
| Deployment | HA `ops-api/templates/deployment.yaml` | evn runs `opsapi:0.0.70` (`:36`), with env `IS_PODIMAGECHECK_ENABLED=Y` and `MY_ECR_REPO` (`:156-159`) and the mounts at `:170-180`. evt and evp are on `0.0.63`, with no webhook and `IS_ARGOWFLINT_ENABLED=N`. |
| PR lint | HA `argo-events/release/non/lint_bitbucket.sh` `minecrvers` (`:1043-1117`) | Reads ALV with `yq` from `/cur_non_all/ops-api/values.yaml` (the `non` copy, so a PR can't lower its own floor), falling back to the PR copy. Logs ERRORHERE and fails if the list is empty. |

**Script rules (current):**
1. **Name not in ALV:** allowed with any tag, from any registry.
2. **Name in ALV, from own ECR** (`MY_ECR_REPO/`): must use an `X.Y.Z` tag. A digest pin, no tag or `:latest` is denied.
3. **Name in ALV, any registry:** if the tag is `X.Y.Z` and below the minimum, denied. Versions are compared numerically per part (`ver_lt`).
4. **Other-registry ALV image with a non-`X.Y.Z` tag:** allowed. Recorded as an open review point; see section 8.

**Decision history.** These superseded options are no longer valid:
- D8-B: "images not in ALV only at the latest ECR tag". Dropped in `f7b096c87c` ("allow non ALV images"), so ECR is never called.
- `failurePolicy: Ignore`. Changed to `Fail` in `20c2941bcf`.
- Script baked into the DF image. Moved into a HA ConfigMap in DF `41e00d9a` ("move script to helm").

**PRs and commits:**
- HA: #31497, merged as `e4ecff01fc`; #31631, merged as `ffc215f9eb`.
- DF: #1215, merged as `c4847212`.
- HA commits on `ck/CGMDATAP-6131_image-jumpbox`: `20c2941bcf`, `6de9bb98d0`, `d29a14700e`, `f7b096c87c`, `f972b9e107`, plus the lint `testset` fix at `:1043`.

## 3. Known leftovers (stale text, not changed)

These describe the dropped D8-B rule and no longer match behaviour. Fix them if the area is touched again:
- **HA `ops-api/values.yaml` comment above `alv:`:** "Images not listed here may only run at their latest ECR version."
- **DF `ops_api_docker.go`, comment above `validatePodImage`:** "matching failurePolicy: Ignore". The webhook is now `Fail`.
- **DF `ops_api_docker.go`, deny message:** "...images not in ALV must be the latest version".
- **HA `ops-api/templates/validatingwebhook/valwebhookconf.yaml:64`, comment on `failurePolicy: Fail`:** "ECR errors still allow". The script no longer calls ECR; it should say "script errors still allow" (Go handler allows on script exit 2, error or 25 s timeout).

## 4. Lint (`linter-man` / PR sensor) - how it really works

- **Changed-file list:** the whole branch compared with `non` (`compare/non...FEATURE_BRANCH`, `:52-53`), not just the last commit.
- **Copying:** changed files under `snapshot`, `orchestration`, `precondition`, `cdh`, `redshift-grants`, `testset` and `coverage-report` are copied into `/all/argo-events/templates/{script,wftemplate,cronwf}` (`:151-184`). `argo-events` is always linted; other folders only when changed (`:443-453`).
- **Each section has its own folder list.** `minecrvers` at `:1043` originally lacked `testset`, so a testset-only PR skipped the ALV check. Fixed on 2026-10-13 by adding `testset`.
  - Still missing `testset`: `:1139` (meta-table vs liquibase check) and the Python extractor fallbacks at `:1572`, `:1615`, `:1641`, `:1699` and `:1741`.
  - `redshift-grants` is still missing from `:1043`.
  - Both of these were left as they are by the user's choice.
- **It only sees rendered output.** `minecrvers` greps `helm template` output (`/output`, `/output_prd_render`, `/output_preprd_render`), not the source.
  - Templates behind `environment "mejico"` never render; no values file sets that value. Changing a version inside one is never caught.
  - When testing, use a template that renders in evn.
- **Version regex gap (latent).** The lower-version regex counts down one part at a time (`:1070-1091`). For a minimum like `0.1.5` it misses `0.0.6` to `0.0.99`. All current entries are `0.0.N`, so nothing is missed today.
- **Test lint script changes before merging.** `linter-man` (HA `argo-events/templates/wftemplate/linter-man.yml`) takes a `linterbranch` parameter. If set, it downloads `argo-events/release/non/lint_bitbucket.sh` from that branch on GitHub instead of using ConfigMap `lint-bitbucket-sh`:
  ```bash
  auto.py argowf submitwf --ns auth --params "featurebranch=<branch-with-changes>" \
    --params "linterbranch=<branch-with-lint-fix>" --params "project=macquarie-sdlc" \
    --params "reponame=cgmde.everest-helm-apps" wftmpl/linter-man
  ```
  The lint branch must be pushed first. Branch names can't contain `'`, `!`, `$`, `&`, `|`, `;`, `<`, `>`, a backtick or `"` (exit 2).
- **Without `linterbranch`, a PR is checked by the linter already deployed** (ConfigMap `lint-bitbucket-sh` in `auth`, from `argo-events/templates/script/lint_bitbucket.yaml`). Lint changes take effect only after the merge to `non` and the argo-events sync.
- **Log markers:** `Checking min version for <name> image...`; `ERRORHERE below image versions are too low must be at least <min> for <name>`.

## 5. Build, deploy and rollback facts

- **Image builds:** only from DF `master` (`sensor-bitbucket.yml:41`, `refs/heads/master`), in evn. The new tag is the highest ECR tag plus one patch. Kaniko pushes to the evn ECR and the evt/evp ECR (account 206686778238) at the same time; there is no promotion step.
- **Argo CD app `ops-api`:** follows HA `non` in evn (`templates/ops-api.yaml:20`; `preprd` for evt, `prd` for evp). Auto-sync is on with `selfHeal: false` and `prune: false` (`:78-80`), so a manual `kubectl` change stays until the next sync.
- **`revisionHistoryLimit: 0`** (`ops-api/values.yaml:7`): `kubectl rollout undo` does not work. Roll back by setting the image or env explicitly.
- **Argo CD uses client-side apply:** fields it never managed can survive a sync. Remove test env vars (for example `ALV_FILE`) by hand.
- **`subPath` mounts don't refresh in a running pod.** After an ALV change, ops-api needs a restart (`reloader.stakater.com/auto: "true"` is set on the Deployment).
- **Fast rollback** (stays until the next ops-api sync):
  - turn the check off: `kubectl -n argocd set env deploy/ops-api-deployment -c ops-api IS_PODIMAGECHECK_ENABLED=N`; or
  - remove the pod webhook: `kubectl patch validatingwebhookconfiguration argo-wf-validating-webhook --type=json -p='[{"op":"remove","path":"/webhooks/1"}]'`. Check first that index 1 is `podimage.validator.ops-api.argocd`.
- **Durable rollback:** a PR to `non` setting the evn toggle to `N` in `deployment.yaml`.
- **Risk with `failurePolicy: Fail`:** if ops-api is unreachable or slower than 30 s, every pod create/update outside `kube-*` namespaces is denied cluster-wide, except `app: ops-api` pods. Script errors still allow.
- **Bypass:** any pod labelled `app: ops-api` skips the check, in any namespace.
- **`clean-not-in-argocd.yaml:18` pins `opsapi:0.0.70` for evn.** The evn PostSync job deletes unmanaged objects older than 60 days in `auth`, `cdh` and `default`. Don't install the ops-api chart a second time.

## 6. How to verify (read-only unless marked)

- **Live ALV:** `kubectl -n argocd get cm ops-api-cm -o jsonpath='{.data.alv\.txt}'`
- **Webhooks registered:** `kubectl get validatingwebhookconfiguration argo-wf-validating-webhook -o jsonpath='{range .webhooks[*]}{.name} {.clientConfig.service.path} {.failurePolicy}{"\n"}{end}'`
- **Admission test without creating anything:** `kubectl -n <ns> run imgtest-$RANDOM --image=<image> --restart=Never --dry-run=server`. A denial includes "image version not allowed".
- **Handler logs:** `kubectl -n argocd logs deploy/ops-api-deployment -c ops-api --since=15m | grep -E 'validatePodImage|ERRORHERE'`
- **Jumpbox inventory scripts** (read-only; run them with `bash file.sh`, never paste them into a shell, because `set -euo pipefail` would kill the login shell), under `/workspace/git.test_fw_support/_NoSync/CK_Tools/bash_quick_scripts/alv/`:
  - `find_list_of_ALVimages_in_ECR.sh` reads the live `ops-api-cm`.
  - `find_list_of_ALVimages_in_ECR_hardcoded.sh` has the 38-entry list built in.
  - Both write to `/tmp/wk`. Output: `alv-pod-images.txt` (source, name, alv_min, image, pod) and `alv-pod-images-below-min.txt` (same columns, with a header).
- **Inventory on 2026-10-12** (evn, `quasar_dataeks_evn_eks_11`):
  - 29 distinct ALV-named images in pods, all from own ECR, none from other registries.
  - All 38 ALV repos exist in own ECR; 14 ALV names had no pod.
  - Below the minimum: `redshiftloader:0.0.114` on `auth/plat-uuid-test` and `auth/rmendhe-sernova`. Owners were never identified.

## 7. evn environment facts (CONFIRMED from the jumpbox, 2026-10-09)

**Cluster and account:**
- Cluster `arn:aws:eks:ap-southeast-2:842602630922:cluster/quasar_dataeks_evn_eks_11`, server `v1.36.4-eks`.
- `MY_ECR_REPO` = `842602630922.dkr.ecr.ap-southeast-2.amazonaws.com/quasar.dataeks.evn.ecr`.

**Environment values:**
- `cluster_context` in evn: `environment=non`, `pipelineBranch=evn`.
- evt and evp both render with `environment=prod`, so `environment "non"` guards are evn-only. evt/evp come from the linter emulation; live values were not checked.

**Jumpbox and tooling:**
- The jumpbox (`ec2-user`) role `syd.quasar.dataeks.evn.142.masterrole` maps to `system:masters` (full admin, S2).
- No `argocd` or `argo` CLI on the jumpbox.
- No Kyverno or Gatekeeper.
- `argocd/ops-api-sa` has no IRSA annotation. Irrelevant now that the script never calls ECR.

**Nimbus dev namespaces:**
- Named `<user>-dev`, labelled `type=nimbus-obj`, and short-lived (hours).
- The `pods-unscoped` quota is 0 and the priority-class quota is 12, so pods probably need a specific PriorityClass. INFERRED, not checked.

**Security findings, reported to the user and not fixed here.** No values are recorded:
- **S1:** a non-expiring legacy SA token for `kubernetes-dashboard` is in plain text in the `core-infra-apps` Application helm parameter `spec.kubernetes_dashboard.dashboard_user_token`. Anyone with Argo CD application `get` can read it, including `role:readnjump`. A copy was also in `/tmp/wk/everest-q-output.txt` on the jumpbox.
- **S2:** the shared jumpbox user is cluster-admin on evn.
- **S3:** `auth/presync-sh` uses `curl -k` and ignores its result (`exit 0`). It exits immediately when `environment=non`.
- **TLS private key in Git:** HA `ops-api/templates/validatingwebhook/valwebhooksec.yaml` (Secret `ops-api-webhook-certs`) contains a `tls.key`.

**Not in any readable repo:** `parent-app`, `core-infra-apps`, AppProject `apps`, `cgmde.everest-helm-infra`, the AWS IaC.

**Log sources for denial history (CONFIRMED from the jumpbox, 2026-10-14):**
- EKS audit log (CloudWatch `/aws/eks/quasar_dataeks_evn_eks_11/cluster`): exists, but the jumpbox role is denied `logs:StartQuery`, `FilterLogEvents` and `GetLogEvents`.
- fluent-bit DaemonSet `auth/fluent-bit` (3 of 3 nodes, ops-api not excluded) ships container logs to Splunk HEC (index `cgm-quasar-nonprod`) and S3 bucket `quasar-datalake-evns-s3-2-1213bbfd7024` (`eks_pod_logs/`); the jumpbox role is denied `s3:ListBucket` on it.
- Live `kubectl logs` covers only the current ops-api pod (replaced at 2026-10-13 23:56:43Z).
- Splunk: the user has access; not queried yet.
- Shared copies: `.github/common-knowledge/infra/`.

## 8. Open items (decisions never made)

- **Other-registry ALV images with non-`X.Y.Z` tags:** keep allowing (a), or also deny (b)? Also, whether `minecrvers` should match whichever is chosen.
- **Sync window:** the order of ALV, script and Deployment changes during a sync.
- **evt/evp:** no enforcement, by design ("non only"). Check evt before any promotion to preprd.
- **Stale text:** the four leftovers in section 3.
- **Lint gaps:** the remaining `testset` and `redshift-grants` gaps listed in section 4.

## 9. Goal 2 - groundwork only (not built)

- **Sort bug, still present:** `sensor-bitbucket.yml:155` picks the "current" tag with `sort -t'.' -k3,3nr`, which sorts on patch only (`0.0.99` ranks above `0.1.0`). Any minor or major bump would make the next build reuse an old series. Fix with `sort -V` or a full `X.Y.Z` sort first.
- **New tags go straight to prod ECRs.** They reach evt/evp at build time, so a validation gate would control only the ALV floor (D6-A), unless the push itself is split (D6-B).
- **Images used in HA:** mostly pinned in templates or `*-values.yaml`. "Find usages" must grep rendered `helm template` output per chart and values file, as `minecrvers` does.
- **Tests to reuse:** the `testset/tests/` pytest suite (run inside the new `automation-image`/`py` tag), and the sensor's existing `sbom` (syft) step for package diffs.
- **D11 major bump for vulnerability fixes:** commit marker (A), PR label (B; the `push_event` payload carries no labels today) or a marker file per image folder (C). Undecided.

## 10. Learnings

- **Read the call site.** Before saying what a check covers, read where it is called and every condition around it, not just the function body. The `:1043` folder list was missed at first.
- **Lint compares the whole branch with `non`.** "It picked the old file, not the new one" turned out to be the earlier commit starting the check, plus a new file that never renders (`mejico` guard).
- **Test lint with something that renders.** Use a template that renders in the target environment.
- **Test lint changes with `linter-man linterbranch=`** before merging.
- **Jumpbox scripts:** give them as files to run with `bash`; `set -euo pipefail` pasted into an interactive shell exits it.
- **Proposed, not approved:** a `debugging.md` R-04 rule ("read call site and gating conditions before describing coverage"). It was never written to the rules.
- **State the window of every count.** `denied=0` from live logs was true only after the ops-api pod replacement; see debugging R-04.
- **Prove read access before building on a log source.** Two scripts were written for CloudWatch (Insights, then FilterLogEvents) before the role was shown to have no read access. Try one small read call on the jumpbox first.
- **Find the log shipper on the cluster, not in the repo.** HA has no fluent-bit config; the DaemonSet `auth/fluent-bit` (`kubectl -n auth get ds fluent-bit`) and its ConfigMap showed the Splunk and S3 outputs.
