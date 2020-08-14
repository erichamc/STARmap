#!/bin/bash
# TODO: How can we pass in proxy.secretToken, auth.google.clientId and auth.google.clientSecret to jupyterhub.yml?

echo
echo "Accessing secrets from Google Cloud"

STARMAP_PROD_KEY="$(gcloud secrets versions access 1 --secret=starmap-prod-key)"

DJ_HOST="$(gcloud secrets versions access 1 --secret=dj-host)"
DJ_USER="$(gcloud secrets versions access 1 --secret=dj-user)"
DJ_PASS="$(gcloud secrets versions access 1 --secret=dj-pass)"

STARMAP_DB_PREFIX="$(gcloud secrets versions access 3 --secret=starmap-db-prefix)"
STARMAP_VIEWER="http://35.188.6.163"
STARMAP_PROCESSED_DATA_PATH="gs://starmap-processing/data"
STARMAP_VIZ_DATA_PATH="gs://starmap-share/data"
STARMAP_DASK_GATEWAY="http://34.71.86.212"  # Not static yet

SQS_QUEUE="starmap-igneous"
SQS_REGION="us-west-1"

AWS_ACCESS_KEY_ID="$(gcloud secrets versions access 1 --secret=aws-access-key-id)"
AWS_SECRET_ACCESS_KEY="$(gcloud secrets versions access 1 --secret=aws-secret-access-key)"

FRONTEND_SECRET_KEY="$(gcloud secrets versions access 1 --secret=frontend-secret-key)"

echo
echo "Deleting secrets in Kubernetes clusters (errors are expected if they do not already exist)"

kubectl delete secret --namespace=jupyterhub croat-test-starmap-prod-key croat-test-hub-secrets
kubectl delete secret --namespace=dask-gateway croat-test-backend-secrets
kubectl delete secret --namespace=starmap croat-test-frontend-secrets

echo
echo "Creating secrets in Kubernetes clusters"

kubectl create secret --namespace=jupyterhub generic croat-test-starmap-prod-key \
    --from-literal=key.json="${STARMAP_PROD_KEY}"

# The following variables need to be in sync with the 10-secretToEnv vars in jupyterhub.yml.
kubectl create secret --namespace=jupyterhub generic croat-test-hub-secrets \
    --from-literal="DJ_HOST=${DJ_HOST}" \
    --from-literal="DJ_USER=${DJ_USER}" \
    --from-literal="DJ_PASS=${DJ_PASS}" \
    --from-literal="STARMAP_DB_PREFIX=${STARMAP_DB_PREFIX}" \
    --from-literal="STARMAP_VIEWER=${STARMAP_VIEWER}" \
    --from-literal="STARMAP_PROCESSED_DATA_PATH=${STARMAP_PROCESSED_DATA_PATH}" \
    --from-literal="STARMAP_VIZ_DATA_PATH=${STARMAP_VIZ_DATA_PATH}" \
    --from-literal="STARMAP_DASK_GATEWAY=${STARMAP_DASK_GATEWAY}" \
    --from-literal="SQS_QUEUE=${SQS_QUEUE}" \
    --from-literal="SQS_REGION=${SQS_REGION}" \
    --from-literal="AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}" \
    --from-literal="AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}"

kubectl create secret --namespace=dask-gateway generic croat-test-backend-secrets \
    --from-literal="AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}" \
    --from-literal="AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}"

kubectl create secret --namespace=starmap generic croat-test-frontend-secrets \
    --from-literal="DJ_HOST=${DJ_HOST}" \
    --from-literal="DJ_USER=${DJ_USER}" \
    --from-literal="DJ_PASS=${DJ_PASS}" \
    --from-literal="STARMAP_DB_PREFIX=${STARMAP_DB_PREFIX}" \
    --from-literal="STARMAP_VIEWER=${STARMAP_VIEWER}" \
    --from-literal="SECRET_KEY=${FRONTEND_SECRET_KEY}"

echo
echo "TODO: Restart all the jobs"
