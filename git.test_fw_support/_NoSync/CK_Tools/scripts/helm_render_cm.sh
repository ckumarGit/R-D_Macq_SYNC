#!/bin/bash
# Render a ConfigMap (or a single template file) from the everest-helm-apps charts.
#
# Usage:
#   Mode 1 (find a ConfigMap by name anywhere under the apps repo):
#     bash helm_render_cm.sh <apps_directory> <configmap_name> <output_file>
#   Mode 2 (render one template file; output is written to the current directory):
#     bash helm_render_cm.sh <template_file>
#
# Examples:
#   # Mode 1: search every chart under the repo for ConfigMap 'redshift-view-update-py'
#   ckuma2 ➜ /workspace/rs_cls $ /workspace/git.test_fw_support/_NoSync/CK_Tools/scripts/helm_render_cm.sh /workspace/cgmde.everest-helm-apps/ redshift-view-update-py redshift_view_update.yaml
#       ConfigMap 'redshift-view-update-py' written to redshift_view_update.yaml
#
#   # Mode 2: validate and render one template; writes ./rendered_redshift_view_update.yaml
#   ckuma2 ➜ /workspace/rs_cls $ /workspace/git.test_fw_support/_NoSync/CK_Tools/scripts/helm_render_cm.sh /workspace/cgmde.everest-helm-apps/argo-events/templates/script/redshift_view_update.yaml
#       Rendered /workspace/cgmde.everest-helm-apps/argo-events/templates/script/redshift_view_update.yaml -> ./rendered_redshift_view_update.yaml
#
# Optional: set CLUSTER_CONTEXT_VALUES to override the default cluster context values file.

CLUSTER_CONTEXT_VALUES="${CLUSTER_CONTEXT_VALUES:-/workspace/git.test_fw_support/.devcontainer/assets/values_cluster_context.yaml}"

log() { echo "$(date -u) $*"; }

usage() {
    echo "Usage: $0 <apps_directory> <configmap_name> <output_file>"
    echo "       $0 <template_file>"
    exit 1
}

# Print the chart root (nearest ancestor directory holding Chart.yaml) of a path.
find_chart_root() {
    local d
    d=$(dirname "$1")
    while [ "$d" != "/" ] && [ "$d" != "." ]; do
        [ -f "$d/Chart.yaml" ] && { echo "$d"; return 0; }
        d=$(dirname "$d")
    done
    return 1
}

# helm_render <chart_dir> [extra helm args...]; rendered YAML to stdout, errors to stderr.
helm_render() {
    local chart_dir=$1; shift
    local parent_dir
    parent_dir=$(dirname "$chart_dir")
    local values_args=(--values "$CLUSTER_CONTEXT_VALUES")
    [ -f "$parent_dir/values.yaml" ] && values_args+=(--values "$parent_dir/values.yaml")
    [ -f "$chart_dir/quasar-non-values.yaml" ] && values_args+=(--values "$chart_dir/quasar-non-values.yaml")
    helm template robot-release "${values_args[@]}" "$chart_dir" "$@"
}

if [ ! -f "$CLUSTER_CONTEXT_VALUES" ]; then
    echo "Cluster context values file $CLUSTER_CONTEXT_VALUES does not exist."
    exit 1
fi

# ---------------------------------------------------------------- Mode 2: file
render_file() {
    local file
    file=$(readlink -f "$1")

    case "$file" in
        *.yaml|*.yml|*.tpl) ;;
        *) echo "ERROR: $file is not a .yaml/.yml/.tpl template."; exit 1 ;;
    esac
    if [ ! -s "$file" ]; then
        echo "ERROR: $file is empty."
        exit 1
    fi

    local chart_dir
    if ! chart_dir=$(find_chart_root "$file"); then
        echo "ERROR: no Chart.yaml found in any parent directory of $file."
        exit 1
    fi
    local rel=${file#"$chart_dir"/}
    case "$rel" in
        templates/*) ;;
        *) echo "ERROR: $file is not under $chart_dir/templates/."; exit 1 ;;
    esac

    # Basic template sanity: balanced action delimiters.
    local opens closes
    opens=$(grep -o '{{' "$file" | wc -l)
    closes=$(grep -o '}}' "$file" | wc -l)
    if [ "$opens" -ne "$closes" ]; then
        echo "ERROR: unbalanced template delimiters in $file ('{{' x$opens, '}}' x$closes)."
        exit 1
    fi

    local out="./rendered_$(basename "$file")"
    local tmp err
    tmp=$(mktemp) err=$(mktemp)

    log "Rendering $file (chart: $chart_dir)"
    if ! helm_render "$chart_dir" --show-only "$rel" > "$tmp" 2> "$err"; then
        echo "ERROR: helm template failed for $file:"
        cat "$err"
        rm -f "$tmp" "$err"
        exit 1
    fi
    if [ ! -s "$tmp" ]; then
        echo "ERROR: $file rendered to nothing (a top-level {{ if }} may be false for the cluster context in $CLUSTER_CONTEXT_VALUES)."
        cat "$err"
        rm -f "$tmp" "$err"
        exit 1
    fi
    if ! yq eval-all '.' "$tmp" > /dev/null 2> "$err"; then
        echo "ERROR: rendered output of $file is not valid YAML:"
        cat "$err"
        rm -f "$tmp" "$err"
        exit 1
    fi

    mv "$tmp" "$out"
    rm -f "$err"
    echo "Rendered $file -> $out"
}

# ------------------------------------------------------- Mode 1: dir + CM name
render_cm() {
    local app_dir=$1 cm_name=$2 output_file=$3

    log "Searching $app_dir for ConfigMap '$cm_name'"
    local files
    files=$(grep -rlE "name:[[:space:]]*[\"']?${cm_name}[\"']?[[:space:]]*$" "$app_dir" \
        --include='*.yaml' --include='*.yml' --include='*.tpl' 2>/dev/null)
    if [ -z "$files" ]; then
        echo "ConfigMap '$cm_name' not found in any template under $app_dir."
        exit 1
    fi

    # Unique chart roots that contain a candidate template.
    local charts=() f c
    while IFS= read -r f; do
        c=$(find_chart_root "$f") || continue
        case " ${charts[*]} " in *" $c "*) ;; *) charts+=("$c") ;; esac
    done <<< "$files"
    if [ ${#charts[@]} -eq 0 ]; then
        echo "Matches for '$cm_name' were found but none sit inside a chart (no Chart.yaml)."
        exit 1
    fi

    local tmp err cm_yaml
    tmp=$(mktemp) err=$(mktemp)
    for c in "${charts[@]}"; do
        log "Helm render for chart: $c"
        if ! helm_render "$c" > "$tmp" 2> "$err"; then
            log "Helm render failed for $c:"
            cat "$err"
            continue
        fi
        cm_yaml=$(yq eval-all "select(.kind == \"ConfigMap\" and .metadata.name == \"$cm_name\")" "$tmp")
        if [ -n "$cm_yaml" ]; then
            echo "$cm_yaml" > "$output_file"
            echo "ConfigMap '$cm_name' written to $output_file (chart: $c)"
            rm -f "$tmp" "$err"
            return 0
        fi
    done
    rm -f "$tmp" "$err"
    echo "ConfigMap '$cm_name' not found in rendered output of: ${charts[*]}"
    echo "(it may be inside a {{ if }} that is false for the cluster context in $CLUSTER_CONTEXT_VALUES)"
    exit 1
}

case $# in
    1) [ -f "$1" ] || { echo "File $1 does not exist."; exit 1; }
       render_file "$1" ;;
    3) [ -d "$1" ] || { echo "Directory $1 does not exist."; exit 1; }
       render_cm "$1" "$2" "$3" ;;
    *) usage ;;
esac
