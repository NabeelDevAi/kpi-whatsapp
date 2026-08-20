from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.submissions, name="submissions"),
    path("submission/<str:phone_number>/", views.submission_detail,
         name="submission_detail"),
    path("submission/<str:phone_number>/reset/", views.reset_submission,
         name="reset_submission"),
    path("turn/<int:turn_id>/", views.turn_detail, name="turn_detail"),
    path("log/", views.http_log, name="http_log"),
    path("simulator/", views.simulator, name="simulator"),
    path("simulator/poll/", views.simulator_poll, name="simulator_poll"),
    path("login/", auth_views.LoginView.as_view(
        template_name="dashboard/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
]
