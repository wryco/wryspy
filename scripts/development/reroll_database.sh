#!/usr/bin/env bash
set -euo pipefail

# Configuration
CONTAINER_NAME="wryspy_mysql_development"
MYSQL_ENV_FILE="./docker/development/mysql/.env.local"
BACKEND_ENV_FILE="./docker/development/backend/.env.local"

# 1. Read current credentials from MySQL .env.local
if [[ ! -f "$MYSQL_ENV_FILE" ]]; then
    echo "Error: $MYSQL_ENV_FILE not found." >&2
    exit 1
fi

set -a
source "$MYSQL_ENV_FILE"
set +a

# Support either MYSQL_ROOT_PASSWORD or ROOT_PASSWORD in the existing env file
CURRENT_ROOT_PASS="${MYSQL_ROOT_PASSWORD:-${ROOT_PASSWORD:-}}"
CURRENT_USER="${MYSQL_USER:-}"

if [[ -z "$CURRENT_ROOT_PASS" || -z "$CURRENT_USER" ]]; then
    echo "Error: Could not read MYSQL_USER or root password from $MYSQL_ENV_FILE" >&2
    exit 1
fi

# 2. Generate 32-character alphanumeric passwords using OpenSSL
NEW_ROOT_PASS=$(openssl rand -base64 256 | tr -dc 'A-Za-z0-9' | head -c 256)
NEW_MYSQL_PASS=$(openssl rand -base64 256 | tr -dc 'A-Za-z0-9' | head -c 256)

# 3. Update passwords inside the running MySQL container
echo "Updating passwords in container '$CONTAINER_NAME'..."
docker exec -i -e MYSQL_PWD="$CURRENT_ROOT_PASS" "$CONTAINER_NAME" mysql -u root <<EOF
ALTER USER 'root'@'localhost' IDENTIFIED BY '${NEW_ROOT_PASS}';
ALTER USER 'root'@'%' IDENTIFIED BY '${NEW_ROOT_PASS}';
ALTER USER '${CURRENT_USER}'@'%' IDENTIFIED BY '${NEW_MYSQL_PASS}';
FLUSH PRIVILEGES;
EOF

# 4. Helper function to safely update keys in .env files
update_env_key() {
    local file="$1"
    local key="$2"
    local value="$3"
    if [[ -f "$file" ]] && grep -q "^${key}=" "$file"; then
        sed -i.bak "s|^${key}=.*|${key}=${value}|" "$file" && rm -f "${file}.bak"
    fi
}

# 5. Update .env.local files
echo "Updating environment files..."
update_env_key "$MYSQL_ENV_FILE" "MYSQL_ROOT_PASSWORD" "$NEW_ROOT_PASS"
update_env_key "$MYSQL_ENV_FILE" "ROOT_PASSWORD" "$NEW_ROOT_PASS"
update_env_key "$MYSQL_ENV_FILE" "MYSQL_PASSWORD" "$NEW_MYSQL_PASS"

update_env_key "$BACKEND_ENV_FILE" "MYSQL_ROOT_PASSWORD" "$NEW_ROOT_PASS"
update_env_key "$BACKEND_ENV_FILE" "ROOT_PASSWORD" "$NEW_ROOT_PASS"
update_env_key "$BACKEND_ENV_FILE" "MYSQL_PASSWORD" "$NEW_MYSQL_PASS"

echo "Done. Passwords rotated successfully."
