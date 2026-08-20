from django.urls import path

from . import views

app_name = "webhook"

urlpatterns = [
    path("webhook/incoming/", views.incoming_webhook, name="incoming"),
    path("simulator/callback/", views.simulator_callback, name="simulator_callback"),
]
