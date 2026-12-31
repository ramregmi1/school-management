from academics.reports import report
from academics.coordinator import coordinator
from academics.office import office
from academics.support import support
from django.contrib import admin
from django.urls import path
from django.views.static import serve
from django.conf import settings
from django.views.decorators.cache import never_cache
from academics import views

dist = settings.BASE_DIR / "web/dist"
urlpatterns = [
    path("", views.index),
    path("admin/", admin.site.urls),
    path("assets/<str:path>", serve, {"document_root": dist / "assets"}),
    path("sw.js", serve, {"document_root": dist, "path": "sw.js"}),
    path("api/coordinator/reports/", never_cache(report)),
    path("api/coordinator/", never_cache(coordinator)),
    path("api/office/", never_cache(office)),
    path("api/support/", never_cache(support)),
    path("api/me/", never_cache(views.me)),
    path("api/auth/", never_cache(views.auth)),
    path("api/files/<str:kind>/<int:pk>/", never_cache(views.download)),
    path("api/export/<str:name>", never_cache(views.export)),
    path("api/<str:role>/<path:path>/", never_cache(views.api)),
]
