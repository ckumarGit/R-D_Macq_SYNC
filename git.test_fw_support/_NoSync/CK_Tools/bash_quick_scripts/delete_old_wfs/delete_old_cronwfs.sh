#!/bin/bash
# filepath: delete_cronwfs_from_list.sh

NAMESPACE="default"  # Change this if your CronWorkflows are in a different namespace

while read -r line; do
  # Extract the first column (name)
  name=$(echo "$line" | awk '{print $1}')
  if [[ -n "$name" ]]; then
    echo "Deleting CronWorkflow: $name"
    # kubectl delete cronworkflow "$name" -n "$NAMESPACE"
  fi
done < cronwflist