#!/bin/bash

echo
echo 'Creating namespaces'
echo

kubectl create namespace downsample
kubectl create namespace viewer

echo
echo "Accessing secrets from Google Cloud"

SQS_URL="https://sqs.us-west-1.amazonaws.com/533153483787/starmap-igneous"
SQS_REGION_NAME="us-west-1"

AWS_ACCESS_KEY_ID="$(gcloud secrets versions access 1 --secret=aws-access-key-id)"
AWS_SECRET_ACCESS_KEY="$(gcloud secrets versions access 1 --secret=aws-secret-access-key)"

echo
echo "Deleting secrets in Kubernetes clusters (errors are expected if they do not already exist)"

kubectl delete secret --namespace=downsample backend-secrets

echo
echo "Creating secrets in Kubernetes clusters"

kubectl create secret --namespace=downsample generic backend-secrets \
    --from-literal="AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}" \
    --from-literal="AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}" \
    --from-literal="SQS_URL=${SQS_URL}" \
    --from-literal="SQS_REGION_NAME=${SQS_REGION_NAME}"

echo
echo "You likely need to restart your jobs"

echo
echo 'Installing Downsample Cluster'
echo
kubectl create -f deploy.yml
