#!/bin/zsh
#This command lists the names of ConfigMaps in the auth namespace that have no labels and were created within the last 48 hours

FROM_LAST_HOURS=48
kubectl get cm -n auth -o json | jq --argjson cutoff "$(($(date +%s) - $FROM_LAST_HOURS * 3600))" -r '
  .items[]
  | select(
      (.metadata.labels == null or .metadata.labels == {}) and
      (.metadata.creationTimestamp | fromdateiso8601) > $cutoff
    )
  | .metadata.name
'