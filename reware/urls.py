from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve
from django.conf import settings

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("main.urls")),
    path("", include("accounts.urls")),
    path("lapak/", include("listings.urls")),
    path("katalog/", include("discovery.urls")),
    path("transaksi/", include("transaksi.urls")),
]

# Uploaded photos. django.conf.urls.static.static() serves them only while DEBUG is on, so
# on PWS they would 404 as soon as DEBUG is turned off. PWS has no separate file server
# for /media/, so Django serves them itself in every mode.
urlpatterns += [
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]
