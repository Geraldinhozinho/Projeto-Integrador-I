from django.shortcuts import render
from django.views.generic import FormView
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
            # 1. Autentica no SUAP
            perfil = autenticar(matricula, senha)

            # 2. Verifica se a matrícula está cadastrada no sistema de frequência
            #    (precisa ser Bolsista ou Supervisor)
            bolsista = Bolsista.objects.filter(matricula=matricula, ativo=True).first()
            supervisor = Supervisor.objects.filter(matricula=matricula, ativo=True).first()

            # Se não for nem bolsista nem supervisor, bloqueia o acesso
            if not bolsista and not supervisor:
                form.add_error(
                    None,
                    "Acesso não autorizado. Sua matrícula não está cadastrada no sistema."
                )
                return self.form_invalid(form)

            # 3. Cria ou busca o usuário Django (usado só para sessão)
            usuario, criado = User.objects.get_or_create(username=matricula)

            # 4. Atualiza informações básicas do usuário
            usuario.first_name = perfil.nome
            usuario.email = perfil.email or ""
            if criado:
                usuario.set_unusable_password()  # senha gerenciada pelo SUAP
            usuario.save()

            # 5. Faz o login (cria a sessão)
            login(self.request, usuario, backend="django.contrib.auth.backends.ModelBackend")

            # 6. Guarda na sessão o tipo de usuário e o ID
            #    Assim, nas outras views, sabemos quem está logado
            if bolsista:
                self.request.session["tipo_usuario"] = "bolsista"
                self.request.session["usuario_id"] = bolsista.id
            else:
                self.request.session["tipo_usuario"] = "supervisor"
                self.request.session["usuario_id"] = supervisor.id

            return super().form_valid(form)

        except SuapAuthError:
            form.add_error(None, "Matrícula ou senha inválidas.")
            return self.form_invalid(form)

        except SuapError:
            form.add_error(None, "Não foi possível acessar o SUAP. Tente novamente.")
            return self.form_invalid(form)