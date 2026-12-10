#!/bin/zsh
# This script will filter and delete the CM created older than "MIN_AGE_DAYS".
# It will exclude if:
#   - The name is in the EXCLUDE_LIST
#   - The name matches any regex in the EXCLUDE_LIST
#   - The age is less than "MIN_AGE_DAYS"
#  - The name is in the preserve_list (file in current directory)

NAMESPACE="auth"
# Exclude list: exact names, prefixes (use ^), or regex patterns
EXCLUDE_LIST=(
  "testset-run-py1"           # exact name
  "jmic-py"                   # exact name
  "^kafka-connect"         # prefix: any name starting with 'testset-validate'
  "^jamil-"
  "-py[0-9]+$"                # regex: any name ending with '-py' followed by digits
)

MIN_AGE_DAYS=30


# Function to check if a name matches any exclude pattern or is in preserve_list
is_excluded() {
  local name="$1"
  # Check exclude patterns
  for pat in "${EXCLUDE_LIST[@]}"; do
    if [[ "$name" =~ $pat ]]; then
      return 0
    fi
  done
  # Check preserve_list file (one name per line, ignore empty/comment lines, trim whitespace)
  if [[ -f "$(dirname "$0")/preserve_list" ]]; then
    while IFS= read -r preserve_name; do
      preserve_name="${preserve_name%%*( )}" # trim trailing spaces
      preserve_name="${preserve_name##*( )}" # trim leading spaces
      [[ -z "$preserve_name" ]] && continue
      [[ "$preserve_name" == \#* ]] && continue
      if [[ "$name" == "$preserve_name" ]]; then
        return 0
      fi
    done < "$(dirname "$0")/preserve_list"
  fi
  return 1
}

# Function to convert AGE string to days
age_to_days() {
  local age="$1"
  local years=0 days=0 hours=0 mins=0
  [[ $age =~ ([0-9]+)y ]] && years=${BASH_REMATCH[1]}
  [[ $age =~ ([0-9]+)d ]] && days=${BASH_REMATCH[1]}
  [[ $age =~ ([0-9]+)h ]] && hours=${BASH_REMATCH[1]}
  [[ $age =~ ([0-9]+)m ]] && mins=${BASH_REMATCH[1]}
  echo $((years*365 + days))
}



# Only process ConfigMaps without labels (not created by CICD)
kubectl get cm -n "$NAMESPACE" --no-headers -o custom-columns=":metadata.name,:metadata.labels" \
  | awk '$2 == "<none>" {print $1}' \
  | while read -r name; do
  # Try to get creationTimestamp first

  cts=$(kubectl get cm "$name" -n "$NAMESPACE" --no-headers -o custom-columns=":metadata.creationTimestamp")
  if [[ -n "$cts" ]]; then
    # Use Python for robust ISO8601 to epoch conversion
    age_epoch=$(python3 -c "import sys,datetime; print(int(datetime.datetime.strptime(sys.argv[1], '%Y-%m-%dT%H:%M:%SZ').timestamp()))" "$cts" 2>/dev/null)
    now=$(date +%s)
    if [[ -z "$age_epoch" ]]; then
      echo "Could not parse creationTimestamp for $name ($cts), skipping."
      continue
    fi
    days=$(( (now - age_epoch) / 86400 ))
  else
    # Fallback: get AGE column from kubectl output
    age_str=$(kubectl get cm "$name" -n "$NAMESPACE" --no-headers | awk '{print $3}')
    if [[ -z "$age_str" ]]; then
      echo "Could not get AGE for $name, skipping."
      continue
    fi
    # Parse AGE string (supports e.g. 2y29d, 290d, etc.)
    years=0; days_num=0
    if [[ "$age_str" =~ ([0-9]+)y ]]; then years=${BASH_REMATCH[1]}; fi
    if [[ "$age_str" =~ ([0-9]+)d ]]; then days_num=${BASH_REMATCH[1]}; fi
    days=$((years*365 + days_num))
  fi

  is_excluded "$name" && echo "Skipping excluded: $name" && continue

  if (( days >= MIN_AGE_DAYS )); then
    echo "Deleting obsolete ConfigMap: $name (age: ${days}d)"
    #kubectl delete cm "$name" -n "$NAMESPACE"
  fi
done