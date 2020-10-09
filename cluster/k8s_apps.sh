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
JHUB_TOKEN="$(gcloud secrets versions access 1 --secret=jhub-token)"
DASKHUB_TOKEN="$(gcloud secrets versions access 1 --secret=jhub-token)"
CLIENT="$(gcloud secrets versions access 1 --secret=jhub-client-id)"
SECRET="$(gcloud secrets versions access 1 --secret=jhub-client-secret)"

echo
echo 'Installing/Updating DaskHub'
echo
helm upgrade \
    --wait \
    --install \
    --namespace dhub \
    dhub dask/daskhub  \
    --version 4.5.1 \
    --values=daskhub.yml \
    --values=daskhub_${MODE}.yml \
    --set jupyterhub.proxy.secretToken="${JHUB_TOKEN}" \
    --set jupyterhub.hub.services.dask-gateway.apiToken="${DASKHUB_TOKEN}" \
    --set jupyterhub.auth.github.clientId="${CLIENT}" \
    --set jupyterhub.auth.github.clientSecret="${SECRET}" \
    --set jupyterhub.auth.dummy.password="${PASSWORD}" \
    --set dask-gateway.gateway.auth.jupyterhub.apiToken="${DASKHUB_TOKEN}"

echo
echo '***********************************************************************************'
echo '***********************************************************************************'
echo '** If https is not working, check logs in traefik container of autohttps pod.    **'
echo '** If the ACME challenge is not working, delete the autohttps pod and wait for   **'
echo '** to restart.                                                                   **'
echo '***********************************************************************************'
echo '***********************************************************************************'
echo

echo
echo 'Installing/Updating frontend'
echo
kubectl apply -f frontend.yml
