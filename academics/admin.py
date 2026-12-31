from django.contrib import admin
from . import models

for model in models.Profile._meta.app_config.get_models():
    admin.site.register(model)
