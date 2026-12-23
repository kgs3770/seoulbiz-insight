"""WSGI config for SeoulBiz Insight."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "seoulbiz.settings")
application = get_wsgi_application()
