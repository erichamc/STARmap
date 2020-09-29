#!/bin/bash

while (( "$#" )); do
  case "$1" in
    -s|--schema)
      if [ -n "$2" ] && [ ${2:0:1} != "-" ]; then
        STARMAP_DB_PREFIX=$2
        shift 2
      else
        echo "Error: Argument for $1 is missing" >&2
        exit 1
      fi
      ;;
    -*|--*=) # unsupported flags
      echo "Error: Unsupported flag $1" >&2
      exit 1
      ;;
    *)
      echo "Error: No position arguments"
      exit 1
      ;;
  esac
done

if [ -z "${STARMAP_DB_PREFIX}" ]; then
    echo "Missing required argument -s/--schema"
    exit -1
fi

# Note that a VPC connector needs to be setup separately.
gcloud functions deploy done-file-monitor-${STARMAP_DB_PREFIX} \
    --entry-point done_file_monitor \
    --service-account starmap-done-file-monitor@starmap-251322.iam.gserviceaccount.com \
    --vpc-connector cloud-function-sql \
    --runtime python37 \
    --trigger-resource starmap-prod \
    --trigger-event google.storage.object.finalize \
    --set-env-vars STARMAP_DB_PREFIX=${STARMAP_DB_PREFIX}
