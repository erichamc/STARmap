# Pipeline Controller

```bash
export CONTROLLER_DTAG=gcr.io/starmap-251322/frontend:v1
docker build -t ${CONTROLLER_DTAG} .
docker push ${CONTROLLER_DTAG}
```

```bash
gcloud compute instances create-with-container frontend \
    --container-image ${CONTROLLER_DTAG} \
    --tags http-server \
    --address 35.223.53.39
```
