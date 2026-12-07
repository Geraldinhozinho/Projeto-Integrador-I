


from django.urls import reverse_lazy
from django.views.generic import RedirectView, TemplateView


class TemplateView(TemplateView):
    template_name = "operacional/index.html"
    
    
    
    
    
        
#REDDIRECIONAMENTO PARA LOGIN
class Redirecionamento(RedirectView):
    url = reverse_lazy('users:login')


class tarefas(TemplateView):
    template_name = "operacional/tarefas.html"

class projeto(TemplateView):
    template_name = "operacional/projeto.html"