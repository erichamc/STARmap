# Data Viewer

The [Neuroglancer](https://github.com/google/neuroglancer) project is used to view data created in
StarMap pipelines.  The neuroglancer repo is cloned and built into a Docker container for deployment.

Make sure the neuroglancer code is checked out.  Git
[submodules](https://git-scm.com/book/en/v2/Git-Tools-Submodules) are used.

```bash
git submodule init
git submodule update
```

Build the image with the commands below.  You can safely ignore warnings about asset size limits, or
any of the following.

- Missiong optional dependency on `fsevents`: these are special for MacOS environements (the build uses Linux)
- Missing peer dependendency on `webpack`: we are not using webpack for serving
- DeprecationWarning: these are not a problem now, but may need fixing at a future date.

```bash
export VIEWER_DTAG=gcr.io/starmap-251322/neuroglancer:v1
docker build -t ${VIEWER_DTAG} .
docker push ${VIEWER_DTAG}
```

Currently, neuroglancer only can view data stored in publicly readable objects.  The following
is an example of setting the access to publicly readable for all objects below a specific
path:

```bash
gsutil acl set -r public-read gs://starmap-dev/data
```

Additionally, due to browser security concerns when doing data fetches, we need to disable
[CORS](http://performantcode.com/web/do-you-really-know-cors) checking.  Essentially,
browsers have to be careful when fetching data from `www.some-other-site.com` if you
are visiting `www.what-i-want-to-view.com`.

```bash
gsutil cors set cors-json-file.json gs://starmap-dev
```

Start the webserver on a cloud computer, and allow the outside world access via HTTP:

```bash
gcloud compute instances create-with-container neuroglancer \
    --container-image ${VIEWER_DTAG} \
    --tags http-server

gcloud compute firewall-rules create allow-http \
    --allow tcp:80 --target-tags http-server
```

## Developers

The IP address assigned during instance creation was reserved for the project.  You can 
see the IP addresses reserved at the
[Reserve a static addresss](https://console.cloud.google.com/networking/addresses/)
page.  It is important that this address match what is in the [CORS file](cors-json-file.json).

## TODOs

- Setup external hostname
- Setup SSL certificates
- Add authentication to neuroglancer for precomputed volumes, so data can be private
