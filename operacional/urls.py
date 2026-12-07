from django.urls import path
from .views import TemplateView
app_name = "operacional"

urlpatterns = [
    path("", TemplateView.as_view(), name="index"),
    path("tarefa/", TemplateView.as_view(template_name="operacional/tarefa.html"), name="tarefa"),
    path("projeto/", TemplateView.as_view(template_name="operacional/projeto.html"), name="projeto"),
]
