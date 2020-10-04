#!/bin/bash
# TODO: How can we pass in proxy.secretToken, auth.google.clientId and auth.google.clientSecret to jupyterhub.yml?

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

echo
echo "Accessing secrets from Google Cloud"

STARMAP_PROD_KEY="$(gcloud secrets versions access 1 --secret=starmap-prod-key)"

GOOGLE_CLIENT_ID="$(gcloud secrets versions access 1 --secret=google-client-id)"
GOOGLE_SECRET_SECRET="$(gcloud secrets versions access 1 --secret=google-client-secret)"

DJ_HOST="$(gcloud secrets versions access 1 --secret=dj-host)"
DJ_USER="$(gcloud secrets versions access 1 --secret=dj-user)"
DJ_PASS="$(gcloud secrets versions access 1 --secret=dj-pass)"

STARMAP_PROCESSED_DATA_PATH="gs://starmap-processing/data"
STARMAP_VIZ_DATA_PATH="gs://starmap-share/data"

# TODO: Find best way to automatically setup and communicate the following 3 IPs.
STARMAP_VIEWER="http://35.188.6.163"  # Used by all clusters.
# STARMAP_DASK_GATEWAY="http://35.226.38.92"  # prod_20200806
STARMAP_DASK_GATEWAY="http://35.226.37.85"  # prod_20200929

SQS_QUEUE="starmap-igneous"
SQS_REGION_NAME="us-west-1"

AWS_ACCESS_KEY_ID="$(gcloud secrets versions access 1 --secret=aws-access-key-id)"
AWS_SECRET_ACCESS_KEY="$(gcloud secrets versions access 1 --secret=aws-secret-access-key)"

FRONTEND_SECRET_KEY="$(gcloud secrets versions access 1 --secret=frontend-secret-key)"

echo
echo "Deleting secrets in Kubernetes clusters (errors are expected if they do not already exist)"

kubectl delete secret --namespace=jupyterhub starmap-prod-key hub-secrets
kubectl delete secret --namespace=dask-gateway backend-secrets
kubectl delete secret --namespace=starmap frontend-secrets

echo
echo "Creating secrets in Kubernetes clusters"

kubectl create secret --namespace=jupyterhub generic starmap-prod-key \
    --from-literal=key.json="${STARMAP_PROD_KEY}"

# The following variables need to be in sync with the 10-secretToEnv vars in jupyterhub.yml.
kubectl create secret --namespace=jupyterhub generic hub-secrets \
    --from-literal="DJ_HOST=${DJ_HOST}" \
    --from-literal="DJ_USER=${DJ_USER}" \
    --from-literal="DJ_PASS=${DJ_PASS}" \
    --from-literal="STARMAP_DB_PREFIX=${STARMAP_DB_PREFIX}" \
    --from-literal="STARMAP_VIEWER=${STARMAP_VIEWER}" \
    --from-literal="STARMAP_PROCESSED_DATA_PATH=${STARMAP_PROCESSED_DATA_PATH}" \
    --from-literal="STARMAP_VIZ_DATA_PATH=${STARMAP_VIZ_DATA_PATH}" \
    --from-literal="STARMAP_DASK_GATEWAY=${STARMAP_DASK_GATEWAY}" \
    --from-literal="SQS_QUEUE=${SQS_QUEUE}" \
    --from-literal="SQS_REGION_NAME=${SQS_REGION_NAME}" \
    --from-literal="AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}" \
    --from-literal="AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}"

kubectl create secret --namespace=dask-gateway generic backend-secrets \
    --from-literal="AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}" \
    --from-literal="AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}" \
    --from-literal="SQS_QUEUE=${SQS_QUEUE}" \
    --from-literal="SQS_REGION_NAME=${SQS_REGION_NAME}"

kubectl create secret --namespace=frontend generic frontend-secrets \
    --from-literal="DJ_HOST=${DJ_HOST}" \
    --from-literal="DJ_USER=${DJ_USER}" \
    --from-literal="DJ_PASS=${DJ_PASS}" \
    --from-literal="STARMAP_DB_PREFIX=${STARMAP_DB_PREFIX}" \
    --from-literal="STARMAP_VIEWER=${STARMAP_VIEWER}" \
    --from-literal="SECRET_KEY=${FRONTEND_SECRET_KEY}" \
    --from-literal="GOOGLE_CLIENT_ID=${GOOGLE_CLIENT_ID}" \
    --from-literal="GOOGLE_CLIENT_SECRET=${GOOGLE_CLIENT_SECRET}"

echo
echo "You likely need to restart your jobs"
