#!/bin/bash

set -a # automatically export all variables
source .env
set +a

: "${MYSQL_ROOT_PASSWORD:?Variable not set or empty}"
: "${DJ_USER:?Variable not set or empty}"
: "${DJ_PASS:?Variable not set or empty}"
: "${STARMAP_DB_PREFIX:?Variable not set or empty}"

# Note that STARMAP_DB_PREFIX needs to have its underscores escaped: ${STARMAP_DB_PREFIX/_/\\_}

cat <<EOD | mysql -h127.0.0.1 -uroot -p"${MYSQL_ROOT_PASSWORD}"
CREATE USER '${DJ_USER}'@'%' IDENTIFIED BY '${DJ_PASS}';
GRANT ALL PRIVILEGES ON \`${STARMAP_DB_PREFIX/_/\\_}\_%\`.* TO '${DJ_USER}'@'%';
CREATE DATABASE IF NOT EXISTS ${STARMAP_DB_PREFIX}_thick;
CREATE DATABASE IF NOT EXISTS ${STARMAP_DB_PREFIX}_thin;
EOD
