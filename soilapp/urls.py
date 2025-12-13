from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("my-reports/", views.my_reports, name="my_reports"),
    path("download/<int:report_id>/", views.download_pdf, name="download_pdf"),
]
