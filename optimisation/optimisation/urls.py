from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static

from solver import views
from solver.views_sensitivity import sensitivity

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.index, name="index"),
    path("historique/", views.historique, name="historique"),
    path("pdf/<int:run_id>/", views.export_pdf_run, name="export_pdf_run"),
    path("sensitivity/<int:scenario_id>/", sensitivity, name="sensitivity"),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)