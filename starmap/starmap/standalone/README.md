#

gcloud container clusters create starmap-cluster \
       --machine-type n1-highmem-32 \
       --disk-size 200 \
       --local-ssd-count 1 \
       --accelerator type=nvidia-tesla-t4,count=2 \
       --metadata="install-nvidia-driver=True" \
       --scopes=cloud-platform,userinfo-email,storage-full,logging-write,service-control,trace \
       --enable-autoscaling \
       --min-nodes=1 \
       --max-nodes=60 \
       --num-nodes=1

kubectl apply -f https://raw.githubusercontent.com/GoogleCloudPlatform/container-engine-accelerators/master/nvidia-driver-installer/cos/daemonset-preloaded.yaml

alias render_template='python -c "from jinja2 import Template; import sys; print(Template(sys.stdin.read()).render());"'

cat starmap/standalone/thin_section.yaml.jinja2 | render_template | kubectl apply -f -
