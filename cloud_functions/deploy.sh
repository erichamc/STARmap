#!/bin/bash

gcloud functions deploy done-file-monitor \
    --entry-point done_file_monitor \
    --service-account starmap-done-file-monitor@starmap-251322.iam.gserviceaccount.com \
    --vpc-connector cloud-function-sql \
    --runtime python37 \
    --trigger-resource starmap-prod \
    --trigger-event google.storage.object.finalize
