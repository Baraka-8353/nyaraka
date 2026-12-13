#!/bin/sh
set -e
echo ">> Migrations..."
python manage.py migrate --noinput
python manage.py collectstatic --noinput
echo ">> Makundi ya msingi na akaunti ya msimamizi..."
python manage.py setup_initial
echo ">> Kuunda index ya Elasticsearch..."
python manage.py reindex || echo "Onyo: reindex imeshindikana; utafutaji utatumia MySQL hadi Elasticsearch ipatikane."
echo ">> Kuanzisha seva..."
exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 300
