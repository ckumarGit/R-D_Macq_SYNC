#!/bin/bash
# filepath: /Users/jdu9/workspace/test_tools/scripts/helm_render.sh

# Usage: bash helm_render.sh <app_directory> <workflow_name> <output_file> [with_configmap]

'''
#[evn] ckuma2@cgmalpha:/workspace/test_workdir/test$ /workspace/git.test_fw_support/_NoSync/CK_Tools/scripts/helm_render.sh /workspace/cgmde.everest-helm-apps/ testset-runner-rls-ondemand test-wf.yml
    Wed Sep 16 01:20:37 AM UTC 2026 Starting Helm render for directory: /workspace/cgmde.everest-helm-apps/
    install.go:225: 2026-09-16 11:20:38.001730166 +1000 AEST m=+0.028113834 [debug] Original chart version: ""
    install.go:242: 2026-09-16 11:20:38.001785708 +1000 AEST m=+0.028169417 [debug] CHART PATH: /workspace/cgmde.everest-helm-apps/testset

#Extracted workflow and referenced ConfigMaps written to test-wf.yml
'''


APP_DIR=$1
WF_NAME=$2
OUTPUT_FILE=$3
WITH_CONFIGMAP=$4

if [ -z "$APP_DIR" ] || [ -z "$WF_NAME" ] || [ -z "$OUTPUT_FILE" ]; then
    echo "Usage: $0 <app_directory> <workflow_name> <output_file> [with_configmap]<optional:configmap1,configmap2,..>"
    exit 1
fi

if [ ! -d "$APP_DIR" ]; then
    echo "Directory $APP_DIR does not exist."
    exit 1
fi

echo "$(date -u) Starting Helm render for directory: $APP_DIR"
ANYFAIL=0
testset_dir="$APP_DIR/testset"
TMP_RENDERED="/tmp/testset-rendered.yaml"

helm template robot-release \
    --debug \
    --values /test_tools/dev_env/values_cluster_context.yaml \
    --values "$APP_DIR/values.yaml" \
    --values "$testset_dir/quasar-non-values.yaml" \
    "$testset_dir" > "$TMP_RENDERED"

if [ $? -ne 0 ]; then
    echo "$(date -u) Helm render failed for $testset_dir"
    rm -f "$TMP_RENDERED"
    exit 1
fi

# Extract the Workflow/CronWorkflow/WorkflowTemplate by name
yq eval-all 'select(
    (.kind == "Workflow" or .kind == "CronWorkflow" or .kind == "WorkflowTemplate")
    and .metadata.name == "'"$WF_NAME"'"
)' "$TMP_RENDERED" > /tmp/wf.yaml

if [ ! -s /tmp/wf.yaml ]; then
    echo "Workflow/CronWorkflow/WorkflowTemplate $WF_NAME not found."
    rm -f "$TMP_RENDERED" /tmp/wf.yaml
    exit 1
fi

if [[ "$WITH_CONFIGMAP" == with_configmap* ]]; then
    > /tmp/cm.yaml
    echo "Extracting ConfigMaps referenced in the workflow spec..."
    if [[ "$WITH_CONFIGMAP" == with_configmap:* ]]; then
        CM_LIST="${WITH_CONFIGMAP#with_configmap:}"
        IFS=',' read -ra CM_NAMES <<< "$CM_LIST"
        for CM_NAME in "${CM_NAMES[@]}"; do
            cm_yaml=$(yq eval-all "select(.kind == \"ConfigMap\" and .metadata.name == \"$CM_NAME\")" "$TMP_RENDERED")
            if [ -n "$cm_yaml" ]; then
                if [ -s /tmp/cm.yaml ]; then
                    echo "---" >> /tmp/cm.yaml
                fi
                echo "$cm_yaml" >> /tmp/cm.yaml
                echo "Extracted ConfigMap: $CM_NAME"
            else
                echo "ConfigMap '$CM_NAME' not found in rendered templates." >&2
            fi
        done
    else
        SKIP_CONFIGMAPS=("privproxy-config" "approle-config")
        should_skip() {
            local name="$1"
            for skip in "${SKIP_CONFIGMAPS[@]}"; do
                if [[ "$name" == "$skip" ]]; then
                    return 0
                fi
            done
            return 1
        }
        # Extract referenced ConfigMap names from the workflow spec (recursively)
        CONFIGMAPS=$(yq eval-all '.. | select(tag == "!!map" and has("volumes")) | .volumes[] | .configMap.name | select(. != null and . != "")' /tmp/wf.yaml)
        CONFIGMAPS="$CONFIGMAPS
    $(yq eval-all '[.. | select(tag == "!!map") | (.configMapRef.name, .configMapKeyRef.name, .configMap)] | .[] | select(tag == "!!str" and . != "")' /tmp/wf.yaml)"
        CONFIGMAPS=$(echo "$CONFIGMAPS" | sort | uniq)
        # Clear cm.yaml before appending
        > /tmp/cm.yaml
        for cm in $CONFIGMAPS; do
            if should_skip "$cm"; then
                echo "Skipping ConfigMap: $cm"
                continue
            fi
            # Only append if not already present in /tmp/cm.yaml
            if ! grep -q "name: $cm" /tmp/cm.yaml 2>/dev/null; then
                cm_yaml=$(yq eval-all "select(.kind == \"ConfigMap\" and .metadata.name == \"$cm\")" "$TMP_RENDERED")
                if [ -n "$cm_yaml" ]; then
                    if [ -s /tmp/cm.yaml ]; then
                        echo "---" >> /tmp/cm.yaml
                    fi
                    echo "$cm_yaml" >> /tmp/cm.yaml
                    echo "Extracted ConfigMap: $cm"
                else
                    echo "Warning: Referenced ConfigMap '$cm' not found in rendered templates." >&2
                fi
            fi
        done
    fi
fi

cat /tmp/wf.yaml > "$OUTPUT_FILE"
if [[ "$WITH_CONFIGMAP" == with_configmap* ]] && [ -s /tmp/cm.yaml ]; then
    echo  "---" >> "$OUTPUT_FILE"
    cat /tmp/cm.yaml >> "$OUTPUT_FILE"
fi

echo "Extracted workflow and referenced ConfigMaps written to $OUTPUT_FILE"

# Cleanup
# rm -f "$TMP_RENDERED" /tmp/wf.yaml /tmp/cm.yaml