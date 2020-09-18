#!/bin/bash

echo
echo "Accessing secrets from Google Cloud"

AWS_ACCESS_KEY_ID="$(gcloud secrets versions access 1 --secret=aws-access-key-id)"
AWS_SECRET_ACCESS_KEY="$(gcloud secrets versions access 1 --secret=aws-secret-access-key)"

echo
echo "Deleting secrets in Kubernetes clusters (errors are expected if they do not already exist)"

kubectl delete secret --namespace=downsample backend-secrets

echo
echo "Creating secrets in Kubernetes clusters"

kubectl create secret --namespace=downsample generic backend-secrets \
    --from-literal="AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}" \
    --from-literal="AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}"

echo
echo "You likely need to restart your jobs"
