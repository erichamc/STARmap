# STARmap

Setup a rule that any server tagged with `http-server` will be allowed
to serve web traffic.

```bash
gcloud compute firewall-rules create allow-http \
    --allow tcp:80 \
    --target-tags http-server
```
