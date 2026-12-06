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
        
        
        
        from django.shortcuts import render
from django.views.generic import FormView
from django.contrib.auth import get_user_model, login
from django.urls import reverse_lazy

from suapy import autenticar, SuapAuthError, SuapError

from operacional.models import Bolsista, Supervisor, Setor
from .forms import LoginForm
from .test_credentials import SUPERVISORES_TESTE


User = get_user_model()


# ============================================================
# VIEW ORIGINAL — NÃO MEXER
# ============================================================
class LoginView(FormView):
    template_name = "users/login.html"
    form_class = LoginForm
    success_url = reverse_lazy("operacional:index")

    def form_valid(self, form):
        matricula = form.cleaned_data["matricula"]
        senha = form.cleaned_data["senha"]

        try:
            perfil = autenticar(matricula, senha)

            bolsista = Bolsista.objects.filter(matricula=matricula, ativo=True).first()
            supervisor = Supervisor.objects.filter(matricula=matricula, ativo=True).first()

            if not bolsista and not supervisor:
                form.add_error(
                    None,
                    "Acesso não autorizado. Sua matrícula não está cadastrada no sistema."
                )
                return self.form_invalid(form)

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

            usuario, criado = User.objects.get_or_create(username=matricula)
            usuario.first_name = perfil.nome
            usuario.email = perfil.email or ""
            if criado:
                usuario.set_unusable_password()
            usuario.save()

            login(self.request, usuario, backend="django.contrib.auth.backends.ModelBackend")

            self.request.session["tipo_usuario"] = tipo_usuario
            self.request.session["usuario_id"] = usuario_id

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



class SupervisorTesteLoginView(FormView):
    """
    Login exclusivo para supervisores de teste.
    Não passa pelo SUAP — usa credenciais fixas definidas em test_credentials.py.
    """
    template_name = "users/login_supervisor_teste.html"
    form_class = LoginForm
    success_url = reverse_lazy("operacional:index")

    def form_valid(self, form):
        matricula = form.cleaned_data["matricula"]
        senha = form.cleaned_data["senha"]

        # 1. Valida contra as credenciais fixas
        dados = SUPERVISORES_TESTE.get(matricula)
        if not dados or dados["senha"] != senha:
            form.add_error(None, "Matrícula ou senha inválidas.")
            return self.form_invalid(form)

        # 2. Busca ou cria o supervisor no banco
        supervisor = self._buscar_ou_criar_supervisor(matricula, dados)

        # 3. Cria/atualiza o User do Django (só para sessão)
        usuario, criado = User.objects.get_or_create(username=matricula)
        usuario.first_name = dados["nome"]
        usuario.email = dados["email"]
        if criado:
            usuario.set_unusable_password()
        usuario.save()

        # 4. Atualiza dados do supervisor com os dados do teste
        supervisor.nome = dados["nome"]
        supervisor.email = dados["email"]
        supervisor.save()

        # 5. Faz o login
        login(self.request, usuario, backend="django.contrib.auth.backends.ModelBackend")

        # 6. Guarda informações na sessão
        self.request.session["tipo_usuario"] = "supervisor"
        self.request.session["usuario_id"] = supervisor.id

        if supervisor.is_supervisor_geral_bolsa:
            self.request.session["tipo_supervisor"] = "geral_bolsa"
        elif supervisor.is_supervisor_geral_projeto:
            self.request.session["tipo_supervisor"] = "geral_projeto"
        else:
            self.request.session["tipo_supervisor"] = "comum"

        return super().form_valid(form)

    def _buscar_ou_criar_supervisor(self, matricula, dados):
        """Busca o supervisor no banco; se não existir, cria."""
        supervisor = Supervisor.objects.filter(matricula=int(matricula)).first()

        if supervisor:
            return supervisor

        # Supervisor comum precisa de setor; geral não
        setor = None
        if dados["tipo"] == "comum":
            setor, _ = Setor.objects.get_or_create(nome="Setor Padrão (Teste)")

        return Supervisor.objects.create(
            matricula=int(matricula),
            nome=dados["nome"],
            email=dados["email"],
            ativo=True,
            is_supervisor_geral_bolsa=(dados["tipo"] == "geral_bolsa"),
            is_supervisor_geral_projeto=(dados["tipo"] == "geral_projeto"),
            setor=setor,
        )