

from operacional.models import Bolsista, Supervisor, Setor
from django.views.generic import FormView, RedirectView
from .forms import LoginForm

from django.urls import reverse, reverse_lazy
from .test_credentials import SUPERVISORES_TESTE

from django.contrib.auth import get_user_model, login
from suapy import autenticar, SuapAuthError, SuapError

User = get_user_model()


# ============================================================
# VIEW ORIGINAL — NÃO MEXER
# ============================================================
class LoginView(FormView):
    template_name = "users/login.html"
    form_class = LoginForm
    success_url = reverse_lazy("operacional:index")

    def get_success_url(self):
        """Retorna a URL de destino após login, respeitando o parâmetro ?next="""
        next_url = self.request.GET.get('next') or self.request.POST.get('next')
        if next_url:
            return next_url
        return reverse('operacional:index')

    def get_context_data(self, **kwargs):
        """Passa o parâmetro next para o template"""
        context = super().get_context_data(**kwargs)
        context['next'] = self.request.GET.get('next', '')
        return context
    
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
                bolsista.email = perfil.email or ""
                self.request.session["foto_usuario"] = perfil.foto
                bolsista.save()
                usuario_id = bolsista.id
                tipo_usuario = "bolsista"
            else:
                supervisor.email = perfil.email or ""
                supervisor.nome = perfil.nome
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


# ============================================================
# NOVA VIEW — Login de supervisores de teste (sem SUAP)
# ============================================================
class SupervisorTesteLoginView(FormView):
    """
    Login exclusivo para supervisores de teste.
    Não passa pelo SUAP — usa credenciais fixas definidas em test_credentials.py.
    """
    template_name = "users/login_supervisor_teste.html"
    form_class = LoginForm
    success_url = reverse_lazy("operacional:index")
    
    def get_success_url(self):
        """Retorna a URL de destino após login, respeitando o parâmetro ?next="""
        next_url = self.request.GET.get('next') or self.request.POST.get('next')
        if next_url:
            return next_url
        return reverse('operacional:index')

    def get_context_data(self, **kwargs):
        """Passa o parâmetro next para o template"""
        context = super().get_context_data(**kwargs)
        context['next'] = self.request.GET.get('next', '')
        return context
    
    def form_valid(self, form):
        matricula = form.cleaned_data["matricula"]
        senha = form.cleaned_data["senha"]

        # 1. Valida contra as credenciais fixas
        dados = SUPERVISORES_TESTE.get(matricula)
        if not dados or dados["senha"] != senha:
            form.add_error(None, "Matrícula ou senha inválidas.")
            return self.form_invalid(form)

        supervisor = self._buscar_ou_criar_supervisor(matricula, dados)

        usuario, criado = User.objects.get_or_create(username=matricula)
        usuario.first_name = dados["nome"]
        usuario.email = dados["email"]
        if criado:
            usuario.set_unusable_password()
        usuario.save()

        supervisor.nome = dados["nome"]
        supervisor.email = dados["email"]
        supervisor.save()

        login(self.request, usuario, backend="django.contrib.auth.backends.ModelBackend")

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
        
class LogoutView(RedirectView):
    url = reverse_lazy("users:login")

    def get(self, request, *args, **kwargs):
        from django.contrib.auth import logout
        logout(request)
        return super().get(request, *args, **kwargs)       