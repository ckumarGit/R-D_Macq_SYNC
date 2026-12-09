#!/bin/bash
# Usage: bash create-test-pod.sh [pod-name] [image]
set -euo pipefail

pod_name="${1:-testpod}"
image="${2:-842602630922.dkr.ecr.ap-southeast-2.amazonaws.com/quasar.dataeks.evn.ecr/marquez-web:0.0.3}"
namespace="auth"

if kubectl -n "$namespace" get pod "$pod_name" >/dev/null 2>&1; then
    read -r -p "Pod $pod_name already exists in $namespace. Delete and recreate it? [y/N] " reply
    case "$reply" in
        y|Y|yes|YES) kubectl -n "$namespace" delete pod "$pod_name" --wait=true ;;
        *) echo "Stopped. Nothing changed."; exit 0 ;;
    esac
fi

kubectl apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: ${pod_name}
  namespace: ${namespace}
spec:
  restartPolicy: Never
  containers:
  - name: ${pod_name}
    image: "${image}"
    # Keeps the container alive; works with plain sh and BusyBox sleep, and exits promptly on delete.
    command: ['sh', '-c', 'trap "exit 0" TERM INT; while :; do sleep 3600 & wait \$!; done']
EOF

if ! kubectl -n "$namespace" wait --for=condition=Ready "pod/$pod_name" --timeout=5m; then
    kubectl -n "$namespace" get pod "$pod_name"
    kubectl -n "$namespace" logs "$pod_name" || true
    exit 1
fi

kubectl -n "$namespace" exec -it "$pod_name" -- sh -c 'command -v bash >/dev/null && exec bash || exec sh'
