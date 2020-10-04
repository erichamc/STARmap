 #!/bin/bash

set -e

while (( "$#" )); do
  case "$1" in
    -p|--password)
      if [ -n "$2" ] && [ ${2:0:1} != "-" ]; then
        PASSWORD=$2
        shift 2
      else
        echo "Error: Argument for $1 is missing" >&2
        exit 1
      fi
      ;;
    -m|--mode)
      if [ -n "$2" ] && [ ${2:0:1} != "-" ]; then
        MODE=$2
        if [ "${MODE}" != "test" ] && [ "${MODE}" != "prod" ]; then
            echo "-m/--mode can only be 'prod' or 'test'"
        fi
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

if [ -z "${MODE}" ]; then
    echo "Missing required argument -m/--mode"
    exit -1
fi

if [ "${MODE}" == "test" ]; then
    if [ -z "${PASSWORD}" ]; then
        echo "For mode=test, required argument -p/--password is missing"
        exit -1
    fi
else
    if [ ! -z "${PASSWORD}" ]; then
        echo "For mode=prod, -p/--password is empty"
        exit -1
    fi
fi


echo
echo 'Accessing Cloud Secrets'
TOKEN="$(gcloud secrets versions access 1 --secret=jhub-token)"
CLIENT="$(gcloud secrets versions access 1 --secret=google-client-id)"
SECRET="$(gcloud secrets versions access 1 --secret=google-client-secret)"


echo
echo 'Installing Dask Cluster (error about "overwrite table with non table" is OK)'
echo
helm upgrade \
    --namespace dask-gateway \
    --install dask-gateway dask-gateway/dask-gateway \
    --version 0.8.0 \
    --values dask_gateway.yml

echo
echo 'Installing JupyterHub'
echo
helm upgrade \
    --namespace jupyterhub \
    --install jupyterhub jupyterhub/jupyterhub \
    --version 0.9.0 \
    --values jupyterhub.yml \
    --values jupyterhub_${MODE}.yml \
    --set proxy.secretToken="${TOKEN}" \
    --set auth.google.clientId="${CLIENT}" \
    --set auth.google.clientSecret="${SECRET}" \
    --set auth.dummy.password="${PASSWORD}"

echo
echo 'Installing frontend'
echo
kubectl create -f frontend.yml
