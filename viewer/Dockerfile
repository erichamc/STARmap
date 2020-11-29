# Container for serving the neuroglancer webapp.
#
# Neuroglancer is a Node.js client-side app which can be deployed as static files.  Using a multi-stage
# build, the files are built in an image containing all the Node build dependencies.  The final image is
# a simple webserver image populated with the neuroglancer website.

FROM node:14.15.1 AS builder
COPY ./neuroglancer /neuroglancer
WORKDIR /neuroglancer
RUN npm install
RUN mkdir -p dist/min
RUN npm run build-min

FROM nginx:alpine
COPY --from=builder /neuroglancer/dist/min /usr/share/nginx/html
