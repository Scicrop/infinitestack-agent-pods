from django.urls import path

from . import views

# Written from "/": the IS launcher mounts the app under its base path.
urlpatterns = [
    path("", views.index),
    path("status", views.status),
    path("me", views.me),
    path("fail", views.fail),
    path("assets/<str:name>", views.asset),
]
