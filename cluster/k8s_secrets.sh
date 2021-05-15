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

echo
echo "Accessing secrets from Google Cloud"

STARMAP_PROD_KEY="$(gcloud secrets versions access 1 --secret=starmap-prod-key)"

FRONTEND_CLIENT_ID="$(gcloud secrets versions access 1 --secret=frontend-client-id)"
FRONTEND_CLIENT_SECRET="$(gcloud secrets versions access 1 --secret=frontend-client-secret)"

DJ_HOST="$(gcloud secrets versions access 1 --secret=dj-host)"
DJ_USER="$(gcloud secrets versions access 1 --secret=dj-user)"
DJ_PASS="$(gcloud secrets versions access 1 --secret=dj-pass)"

WORKER_TOKEN="$(gcloud secrets versions access 1 --secret=worker-token)"

STARMAP_PROCESSED_DATA_PATH="gs://starmap-processing/data"
STARMAP_VIZ_DATA_PATH="gs://starmap-viewer/data"

STARMAP_VIEWER="http://viewer.starmap.dlab.science"
STARMAP_NGAUTH_SERVER="https://starmap-251322.appspot.com"

SQS_QUEUE="starmap-igneous"
SQS_REGION_NAME="us-west-1"
SQS_URL="https://sqs.us-west-1.amazonaws.com/533153483787/starmap-igneous"

AWS_ACCESS_KEY_ID="$(gcloud secrets versions access 1 --secret=aws-access-key-id)"
AWS_SECRET_ACCESS_KEY="$(gcloud secrets versions access 1 --secret=aws-secret-access-key)"

SECRET_KEY="$(gcloud secrets versions access 1 --secret=frontend-secret-key)"

JHUB_TOKEN="$(gcloud secrets versions access 1 --secret=jhub-token)"
JHUB_CLIENT_ID="$(gcloud secrets versions access 1 --secret=jhub-client-id)"
JHUB_CLIENT_SECRET="$(gcloud secrets versions access 1 --secret=jhub-client-secret)"

echo
echo "Deleting secrets in Kubernetes clusters (errors are expected if they do not already exist)"

kubectl delete secret --namespace=starmap starmap-prod-key db-secrets aws-secrets frontend-secrets common-secrets

echo
echo "Creating secrets in Kubernetes clusters"

kubectl create secret --namespace=starmap generic starmap-prod-key \
    --from-literal=key.json="${STARMAP_PROD_KEY}"

kubectl create secret --namespace=starmap generic db-secrets \
    --from-literal="DJ_HOST=${DJ_HOST}" \
    --from-literal="DJ_PASS=${DJ_PASS}" \
    --from-literal="DJ_USER=${DJ_USER}" \
    --from-literal="STARMAP_DB_PREFIX=${STARMAP_DB_PREFIX}"

kubectl create secret --namespace=starmap generic aws-secrets \
    --from-literal="AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}" \
    --from-literal="AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}" \
    --from-literal="SQS_QUEUE=${SQS_QUEUE}" \
    --from-literal="SQS_REGION_NAME=${SQS_REGION_NAME}" \
    --from-literal="SQS_URL=${SQS_URL}"

kubectl create secret --namespace=starmap generic frontend-secrets \
    --from-literal="STARMAP_NGAUTH_SERVER=${STARMAP_NGAUTH_SERVER}" \
    --from-literal="SECRET_KEY=${SECRET_KEY}" \
    --from-literal="FRONTEND_CLIENT_ID=${FRONTEND_CLIENT_ID}" \
    --from-literal="FRONTEND_CLIENT_SECRET=${FRONTEND_CLIENT_SECRET}"

kubectl create secret --namespace=starmap generic common-secrets \
    --from-literal="STARMAP_PROCESSED_DATA_PATH=${STARMAP_PROCESSED_DATA_PATH}" \
    --from-literal="STARMAP_VIEWER=${STARMAP_VIEWER}" \
    --from-literal="STARMAP_VIZ_DATA_PATH=${STARMAP_VIZ_DATA_PATH}" \
    --from-literal="WORKER_TOKEN=${WORKER_TOKEN}"

echo "Creating secrets.yaml file"

cat > secrets.yaml << EOF
daskhub:
  jupyterhub:
    proxy:
      secretToken: ${JHUB_TOKEN}
    hub:
      services:
        dask-gateway:
          apiToken: ${JHUB_TOKEN}
    auth:
      github:
        clientId: ${JHUB_CLIENT_ID}
        clientSecret: ${JHUB_CLIENT_SECRET}
  dask-gateway:
    gateway:
      auth:
        jupyterhub:
          apiToken: ${JHUB_TOKEN}
EOF

echo
echo "You likely need to restart your jobs"
