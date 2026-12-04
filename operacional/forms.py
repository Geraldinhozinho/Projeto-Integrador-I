



from django import forms
from django.core.exceptions import ValidationError
from .models import Projeto, Supervisor, Bolsista

class LoginForm(forms.Form):

    matricula = forms.CharField(
        label="Matrícula",
        max_length=20
    )

    senha = forms.CharField(
        label="Senha",
        widget=forms.PasswordInput
    )


class ProjetoForm(forms.ModelForm):

    def clean_responsaveis(self):
        responsaveis = self.cleaned_data['responsaveis']

        if responsaveis.filter(ativo=False).exists():
            raise ValidationError(
                'Não é possível selecionar supervisores inativos.'
            )

        return responsaveis

    class Meta:
        model = Projeto
        fields = [
            'categoria',
            'numero_edital',
            'nome',
            'data_inicio',
            'data_fim',
            'responsaveis'
        ]