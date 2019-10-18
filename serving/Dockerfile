# Container for serving the neuroglancer webapp.
#
# Neuroglancer is a Node.js client-side app which can be deployed as static files.  Using a multi-stage
# build, the files are built in an image containing all the Node build dependencies.  The final image is
# a simple webserver image populated with the neuroglancer website.
#
# Build with:
# $ docker build -t gcr.io/starmap-251322/neuroglancer:v1

FROM node:10 AS builder
COPY ./neuroglancer /neuroglancer
WORKDIR /neuroglancer
RUN npm install
RUN npm update
RUN npm audit fix
RUN npm install handlebars  # Manual fix of high severity vulnerability
RUN npm run build-min

FROM nginx:alpine
COPY --from=builder /neuroglancer/dist/min /usr/share/nginx/html
