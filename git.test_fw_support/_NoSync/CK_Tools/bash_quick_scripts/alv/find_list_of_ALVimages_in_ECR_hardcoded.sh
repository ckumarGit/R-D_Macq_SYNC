#!/usr/bin/env bash
# Read-only. Lists pod images whose name (after last '/') is in ALV, split into own ECR (MY_ECR_REPO) vs other registry.
# ALV and MY_ECR_REPO are hardcoded below (alv: in ops-api/values.yaml on ck/CGMDATAP-6131_image-jumpbox, 2026-10-13),
# so this does not need ops-api-cm/alv.txt to be deployed. Refresh the list if values.yaml alv: changes.
# Only writes under $WORKDIR. Run on the jumpbox with the evn kube context selected.
# Optional overrides: WORKDIR, MY_ECR_REPO, SKIP_ECR=1 (skip the aws ecr repo check).
set -euo pipefail

WORKDIR="${WORKDIR:-/tmp/wk}"
ECR="${MY_ECR_REPO:-842602630922.dkr.ecr.ap-southeast-2.amazonaws.com/quasar.dataeks.evn.ecr}"
ECR="${ECR%/}"
mkdir -p "$WORKDIR"

cat > "$WORKDIR/alv.txt" <<'EOF'
akhq:0.0.6
alertmanager:0.0.7
automation-image:0.0.93
connectdbsink:0.0.10
connectdbzoraclesrc:0.0.2
connectdbzpostgressrc:0.0.2
connects3sink:0.0.6
connectsolacesrc:0.0.8
connectxmltransform:0.0.8
cp-schema-registry:0.0.8
dbpull:0.0.15
dbt:0.0.13
deployview:0.0.2
filtmsg:0.0.3
grantsync:0.0.5
greatexpectations:0.0.2
jshell:0.0.7
jupyterhub:0.0.7
jupyterusrimg:0.0.22
kafka-prometheus-jmx-exporter:0.0.4
kaniko:0.0.5
kctl:0.0.2
kubelet-stats-exporter:0.0.4
lak:0.0.14
lint:0.0.51
liquibase-redshift:0.0.8
maccap-py:0.0.8
opsapi:0.0.63
platapi:0.0.210
py:0.0.21
rclone:0.0.7
recon:0.0.6
redshiftloader:0.0.121
s3replay:0.0.15
sftpgo:0.0.8
spark-docker-kubernetes:0.0.12
sparkoperatork8s:0.0.3
superset:0.0.4
EOF

echo "context=$(kubectl config current-context) ecr=$ECR alv_entries=$(wc -l < "$WORKDIR/alv.txt")"

kubectl get pods -A -o jsonpath='{range .items[*]}{.metadata.namespace}/{.metadata.name}{" "}{range .spec.containers[*]}{.image}{" "}{end}{range .spec.initContainers[*]}{.image}{" "}{end}{range .spec.ephemeralContainers[*]}{.image}{" "}{end}{"\n"}{end}' > "$WORKDIR/pods.txt"

awk -v ecr="$ECR/" '
  NR==FNR { split($0,a,":"); alv[a[1]]=a[2]; next }
  { for (i=2;i<=NF;i++) { img=$i; ref=img; sub(/.*\//,"",ref); sub(/@.*/,"",ref); name=ref; sub(/:.*/,"",name)
      if (!(name in alv)) continue
      src=(index(img,ecr)==1)?"own":"other"
      print src "\t" name "\t" alv[name] "\t" img "\t" $1 } }' "$WORKDIR/alv.txt" "$WORKDIR/pods.txt" \
  | sort -u > "$WORKDIR/alv-pod-images.txt"

echo
echo "== distinct ALV-named images by source"
cut -f1,4 "$WORKDIR/alv-pod-images.txt" | sort -u | cut -f1 | sort | uniq -c

echo
echo "== per ALV name: distinct images from own ECR / other registry"
awk -F'\t' '!seen[$1 FS $4]++ { c[$2 FS $1]++; n[$2]=1 }
  END { for (k in n) printf "%-34s own=%d other=%d\n", k, c[k FS "own"]+0, c[k FS "other"]+0 }' "$WORKDIR/alv-pod-images.txt" | sort

echo
echo "== ALV-named images NOT from own ECR (image <tab> pod)"
awk -F'\t' '$1=="other" { print $4 "\t" $5 }' "$WORKDIR/alv-pod-images.txt"

awk -F'\t' '
  BEGIN { print "source\tname\talv_min\timage\tpod" }
  { ref=$4; sub(/.*\//,"",ref); sub(/@.*/,"",ref); tag=(ref ~ /:/) ? ref : ""; sub(/^[^:]*:/,"",tag)
    if (tag !~ /^[0-9]+\.[0-9]+\.[0-9]+$/) next
    split(tag,a,"."); split($3,b,".")
    for (i=1;i<=3;i++) {
      if (a[i]+0 < b[i]+0) { print; break }
      if (a[i]+0 > b[i]+0) break
    } }' "$WORKDIR/alv-pod-images.txt" > "$WORKDIR/alv-pod-images-below-min.txt"

echo
echo "== ALV names with no pod in cluster"
cut -d: -f1 "$WORKDIR/alv.txt" | sort -u > "$WORKDIR/alv-names.txt"
cut -f2 "$WORKDIR/alv-pod-images.txt" | sort -u | comm -23 "$WORKDIR/alv-names.txt" -

echo
echo "== ALV names with no repo under own ECR"
if [ "${SKIP_ECR:-0}" = "1" ]; then
  echo "skipped (SKIP_ECR=1)"
elif ! aws sts get-caller-identity >/dev/null 2>&1; then
  echo "skipped (no AWS credentials on this shell)"
else
  REGION=$(echo "$ECR" | cut -d. -f4)
  PREFIX="${ECR#*/}"
  while read -r n; do
    aws ecr describe-repositories --region "$REGION" --repository-names "$PREFIX/$n" >/dev/null 2>&1 || echo "$n"
  done < "$WORKDIR/alv-names.txt"
fi

echo
echo "detail (source, name, alv_min, image, pod): $WORKDIR/alv-pod-images.txt"
echo "below ALV minimum, with header ($(($(wc -l < "$WORKDIR/alv-pod-images-below-min.txt") - 1)) rows): $WORKDIR/alv-pod-images-below-min.txt"
