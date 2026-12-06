from django.shortcuts import render
from django.views.generic import FormView, RedirectView
from django.contrib.auth import get_user_model, login
from django.urls import reverse_lazy

from suapy import autenticar, SuapAuthError, SuapError

from operacional.models import Bolsista, Supervisor
from .forms import LoginForm


User = get_user_model()


class LoginView(FormView):
    template_name = "users/login.html"
    form_class = LoginForm
    success_url = reverse_lazy("operacional:index")

    def form_valid(self, form):
        matricula = form.cleaned_data["matricula"]
        senha = form.cleaned_data["senha"]

        try:
            # 1. Autentica no SUAP e pega os dados do perfil
            perfil = autenticar(matricula, senha)
            
            # 2. Verifica se a matrícula está cadastrada no sistema de frequência
            #    (precisa ser Bolsista ou Supervisor, mesmo que só com a matrícula)
            bolsista = Bolsista.objects.filter(matricula=matricula, ativo=True).first()
            supervisor = Supervisor.objects.filter(matricula=matricula, ativo=True).first()

            # Se não for nem bolsista nem supervisor, bloqueia o acesso
            if not bolsista and not supervisor:
                form.add_error(
                    None,
                    "Acesso não autorizado. Sua matrícula não está cadastrada no sistema."
                )
                return self.form_invalid(form)

            # 3. Atualiza os dados pessoais com as informações da API
            #    (fonte única de verdade = SUAP)
            if bolsista:
                bolsista.nome = perfil.nome
                bolsista.email = perfil.email or ""
                self.request.session["foto_usuario"] = perfil.foto
                bolsista.save()

                usuario_id = bolsista.id
                tipo_usuario = "bolsista"
            else:
                supervisor.nome = perfil.nome
                supervisor.email = perfil.email or ""
                self.request.session["foto_usuario"] = perfil.foto
                supervisor.save()

                usuario_id = supervisor.id
                tipo_usuario = "supervisor"

            # 4. Cria ou busca o usuário Django (usado só para sessão)
            usuario, criado = User.objects.get_or_create(username=matricula)

            # 5. Atualiza informações básicas do usuário Django
            usuario.first_name = perfil.nome
            usuario.email = perfil.email or ""
            if criado:
                usuario.set_unusable_password()  # senha gerenciada pelo SUAP
            usuario.save()

            # 6. Faz o login (cria a sessão)
            login(self.request, usuario, backend="django.contrib.auth.backends.ModelBackend")


            # 7. Guarda na sessão o tipo de usuário e o ID
            self.request.session["tipo_usuario"] = tipo_usuario
            self.request.session["usuario_id"] = usuario_id

            # Se for supervisor, guarda também o tipo específico (para o menu)
            if supervisor:
                if supervisor.is_supervisor_geral_bolsa:
                    self.request.session["tipo_supervisor"] = "geral_bolsa"
                elif supervisor.is_supervisor_geral_projeto:
                    self.request.session["tipo_supervisor"] = "geral_projeto"
                else:
                    self.request.session["tipo_supervisor"] = "comum"
            
            return super().form_valid(form)

        except SuapAuthError:
            form.add_error(None, "Matrícula ou senha inválidas.")
            return self.form_invalid(form)

        except SuapError:
            form.add_error(None, "Não foi possível acessar o SUAP. Tente novamente.")
            return self.form_invalid(form)
        
class LogoutView(RedirectView):
    url = reverse_lazy("users:login")

    def get(self, request, *args, **kwargs):
        from django.contrib.auth import logout
        logout(request)
        return super().get(request, *args, **kwargs)       
        
        
        
        