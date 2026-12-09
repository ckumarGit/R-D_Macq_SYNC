#!/usr/bin/env bash
# Mirror /cmd (or ~/cmd on the Mac) into git.test_fw_support/_NoSync/CK_Tools/cmd.
# Commands used:
#   find <target> -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +   # empty the target folder
#   cp -a -- <source>/. <target>/                                # copy everything across

(
    set -euo pipefail

    primary_source_dir="/cmd"
    primary_target_dir="/workspace/git.test_fw_support/_NoSync/CK_Tools/cmd"
    fallback_source_dir="/Users/ckuma2/cmd"
    fallback_target_dir="/Users/ckuma2/SourceTree/git.test_fw_support/_NoSync/CK_Tools/cmd"

    if [[ -d "$primary_source_dir" && -d "$primary_target_dir" ]]; then
        source_dir="$primary_source_dir"
        target_dir="$primary_target_dir"
    elif [[ -d "$fallback_source_dir" && -d "$fallback_target_dir" ]]; then
        source_dir="$fallback_source_dir"
        target_dir="$fallback_target_dir"
    else
        printf 'No valid source/target mapping found. Checked: %s -> %s and %s -> %s\n' \
            "$primary_source_dir" \
            "$primary_target_dir" \
            "$fallback_source_dir" \
            "$fallback_target_dir" >&2
        exit 1
    fi

    if [[ "$source_dir" == "$target_dir" ]]; then
        printf 'Source and target directories must be different: %s\n' "$source_dir" >&2
        exit 1
    fi

    find "$target_dir" -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +
    cp -a -- "$source_dir"/. "$target_dir"/

    printf 'Synced %s to %s\n' "$source_dir" "$target_dir"
)