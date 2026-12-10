from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health, name="health"),
    path("geocode/", views.geocode_view, name="geocode"),
    path("routes/", views.routes_view, name="routes"),
    path("heatmap/", views.heatmap_view, name="heatmap"),
]