#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt

# Generate static assets & prospectus before collectstatic
python manage.py shell -c "from core.services.demo_assets import ensure_static_editorial_assets; ensure_static_editorial_assets()"
python manage.py collectstatic --noinput

# Apply migrations & seed demo data if DATABASE_URL is available during build
if [ -n "${DATABASE_URL:-}" ]; then
  python manage.py migrate --noinput
  python manage.py createcachetable
  python manage.py seed_demo
fi
