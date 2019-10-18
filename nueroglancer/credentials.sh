#/bin/bash

mkdir -p ~/.cloudvolume/secrets/
# mv aws-secret.json ~/.cloudvolume/secrets/ # needed for Amazon
mv google-secret.json ~/.cloudvolume/secrets/ # needed for Google
# mv boss-secret.json ~/.cloudvolume/secrets/ # needed for the BOSS
#mv matrix-secret.json ~/.cloudvolume/secrets/ # needed for Matrix