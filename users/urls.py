from django.urls import path
from .views import LoginView, LogoutView, SupervisorTesteLoginView

app_name = "users"

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("login/1", SupervisorTesteLoginView.as_view(), name="login_supervisor_teste"),
    path("logout/", LogoutView.as_view(), name="logout")
]