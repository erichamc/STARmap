# Pipeline Frontend

```bash
export FRONTEND_DTAG=gcr.io/starmap-251322/frontend:v1
docker build -t ${FRONTEND_DTAG} . && docker push ${FRONTEND_DTAG}
```

```bash
gcloud compute instances create-with-container frontend \
    --container-image ${FRONTEND_DTAG} \
    --tags http-server \
    --address 35.223.53.39
```
