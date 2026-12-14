#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ ! -x ".venv/bin/python" ]; then
  echo "Error: Virtual environment (.venv/bin/python) not found in $SCRIPT_DIR."
  read -r -p "Press Enter to close..."
  exit 1
fi

open_browser() {
  local url="http://127.0.0.1:8000/"
  if command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$url" >/dev/null 2>&1 &
  elif command -v firefox >/dev/null 2>&1; then
    firefox "$url" >/dev/null 2>&1 &
  fi
}

# If already running on port 8000, simply open the browser
if .venv/bin/python -c "import socket; s = socket.create_connection(('127.0.0.1', 8000), 1); s.close()" 2>/dev/null; then
  echo "Meridian Academy Demo is already running at http://127.0.0.1:8000/"
  open_browser
  read -r -p "Press Enter to close..."
  exit 0
fi

# Ensure PostgreSQL is running on 127.0.0.1:5432
if command -v pg_isready >/dev/null 2>&1; then
  if ! pg_isready -h 127.0.0.1 -p 5432 >/dev/null 2>&1; then
    echo "PostgreSQL is not running. Attempting to start postgresql service..."
    if command -v systemctl >/dev/null 2>&1; then
      sudo systemctl start postgresql || true
    fi
    if ! pg_isready -h 127.0.0.1 -p 5432 >/dev/null 2>&1; then
      echo "Could not connect to PostgreSQL on 127.0.0.1:5432."
      read -r -p "Press Enter to close..."
      exit 1
    fi
  fi
fi

# Verify role/database exists and schema/demo data is ready
if ! .venv/bin/python manage.py check --database default >/dev/null 2>&1; then
  echo "Initializing PostgreSQL role and database (elite_academy_demo)..."
  psql -h 127.0.0.1 -p 5432 -U postgres -tc "SELECT 1 FROM pg_roles WHERE rolname='academy_user'" | grep -q 1 \
    || psql -h 127.0.0.1 -p 5432 -U postgres -c "CREATE USER academy_user WITH PASSWORD 'demo_pass_123' CREATEDB;"
  psql -h 127.0.0.1 -p 5432 -U postgres -tc "SELECT 1 FROM pg_database WHERE datname='elite_academy_demo'" | grep -q 1 \
    || psql -h 127.0.0.1 -p 5432 -U postgres -c "CREATE DATABASE elite_academy_demo OWNER academy_user;"
  .venv/bin/python manage.py migrate
  .venv/bin/python manage.py createcachetable
  .venv/bin/python manage.py seed_demo
fi

echo "Starting Meridian Academy of Sciences (Demo Prototype)..."
echo "Public URL : http://127.0.0.1:8000/"
echo "Admin URL  : http://127.0.0.1:8000/admin/  (admin / admin123)"
echo "Press Ctrl+C to stop the server."
echo ""

(sleep 2 && open_browser) &
exec .venv/bin/python manage.py runserver 127.0.0.1:8000
