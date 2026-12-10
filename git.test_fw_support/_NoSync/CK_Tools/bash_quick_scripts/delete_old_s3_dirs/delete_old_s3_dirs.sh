#!/bin/bash
#chmod +x delete_old_s3_dirs.sh
# Set your S3 path
S3_PATH="s3://quasar-datalake-evns-s3-2-1213bbfd7024/test/debug/"
NO_DAYS_TO_KEEP=90
# Get today's date in seconds since epoch
NOW=$(date +%s)

# List all directories, extract the timestamp, and check age
aws s3 ls "$S3_PATH" | awk '/PRE/ {print $2}' | sed 's#/##' | while read dir; do
  # Parse timestamp from directory name
  DIR_DATE=$(echo "$dir" | cut -c1-8)
  DIR_TIME=$(echo "$dir" | cut -c9-14)
  # Convert to date string
  DIR_DATE_STR="${DIR_DATE}${DIR_TIME}"
  # Convert to epoch
  DIR_EPOCH=$(date -j -f "%Y%m%d%H%M%S" "$DIR_DATE_STR" "+%s" 2>/dev/null)
  # If conversion failed, skip
  if [ -z "$DIR_EPOCH" ]; then
    continue
  fi
  # Calculate age in days
  AGE=$(( (NOW - DIR_EPOCH) / 86400 ))
  if [ "$AGE" -gt $NO_DAYS_TO_KEEP ]; then
    echo "Deleting $S3_PATH$dir/ (age: $AGE days)"
    aws s3 rm --recursive "$S3_PATH$dir/"
  fi
done