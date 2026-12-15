from django import forms
from django.utils import timezone
from django.db.models import Q
from .models import Justificativa, ParticipacaoProjeto, Projeto, TarefaBolsista, CalendarioAcademico, Setor, Supervisor

class JustificativaForm(forms.ModelForm):
    MOTIVO_CHOICES = [
        ('', 'Selecione...'),
        ('MEDICO', 'Atestado Médico'),
        ('PESSOAL', 'Motivo Pessoal'),
        ('ACADEMICO', 'Compromisso Acadêmico'),
        ('FAMILIA', 'Problema Familiar'),
        ('OUTRO', 'Outro'),
    ]

    motivo = forms.ChoiceField(
        choices=MOTIVO_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'}),
        label='Motivo'
    )
    
    data_inicio = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        label='Data de Início'
    )
    
    data_final = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        label='Data Final'
    )

    informacao_complementar = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 6, 
            'class': 'form-control', 
            'placeholder': 'Descreva detalhes adicionais sobre a justificativa...'
        }),
        required=False,
        label='Informação Complementar'
    )

    anexo = forms.FileField(
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': '.pdf,.jpg,.jpeg,.png'
        }),
        label='Anexo'
    )

    class Meta:
        model = Justificativa
        fields = ['data_inicio', 'data_final', 'motivo', 'informacao_complementar', 'anexo']

    def clean(self):
        """Validação extra para garantir que a data final não seja anterior à inicial"""
        cleaned_data = super().clean()
        data_inicio = cleaned_data.get('data_inicio')
        data_final = cleaned_data.get('data_final')

        if data_inicio and data_final:
            if data_final < data_inicio:
                raise forms.ValidationError({
                    'data_final': 'A data final não pode ser anterior à data de início.'
                })
        
        return cleaned_data


class JustificativaAcaoForm(forms.Form):
    ACAO_CHOICES = [
        ('aprovar', 'Aprovar'),
        ('rejeitar', 'Rejeitar'),
    ]
    acao = forms.ChoiceField(choices=ACAO_CHOICES, widget=forms.HiddenInput())
    motivo_rejeicao = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 4, 
            'class': 'form-control',
            'placeholder': 'Ex.: Documento ilegível, prazo fora do permitido...'
        }),
        required=True,
        label='Motivo da Rejeição'
    )
    

class NovaTarefaForm(forms.ModelForm):

    def __init__(self, *args, bolsista=None, tipo=None, projeto=None, **kwargs):
        super().__init__(*args, **kwargs)

        if tipo == 'bolsa':
            self.fields['projeto'].required = False
            self.fields['projeto'].widget = forms.HiddenInput()

        elif tipo == 'projeto':
            self.fields['projeto'].required = True

            if projeto:
                self.fields['projeto'].queryset = Projeto.objects.filter(
                    id=projeto.id
                )

                self.fields['projeto'].initial = projeto

                # Impede que o usuário troque o projeto selecionado.
                self.fields['projeto'].disabled = True

            else:
                self.fields['projeto'].queryset = Projeto.objects.none()
                
        self.fields['data_limite'].required = True
    
    def clean_data_limite(self):
        data_limite = self.cleaned_data.get('data_limite')

        if data_limite:
            if timezone.is_naive(data_limite):
                data_limite = timezone.make_aware(
                    data_limite,
                    timezone.get_current_timezone()
                )

            if data_limite.date() < timezone.localdate():
                raise forms.ValidationError(
                    'A data limite não pode ser anterior ao dia atual.'
                )

        return data_limite

    class Meta:
        model = TarefaBolsista
        fields = [
            'titulo',
            'projeto',
            'descricao',
            'data_limite',
            'prioridade',
            'status',
            'anexo'
        ]

        labels = {
            'titulo': 'Título',
            'projeto': 'Projeto',
            'descricao': 'Descrição',
            'anexo': 'Anexo',
            'data_limite': 'Data Limite',
            'prioridade': 'Prioridade',
            'status': 'Status',
        }

        widgets = {
            'titulo': forms.TextInput(attrs={'class': 'form-control'}),
            'projeto': forms.Select(attrs={'class': 'form-control'}),
            'descricao': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4
            }),
            'data_limite': forms.DateTimeInput(
                format='%Y-%m-%dT%H:%M',
                attrs={
                    'type': 'datetime-local',
                    'class': 'form-control'
                }
            ),
            'prioridade': forms.Select(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'anexo': forms.ClearableFileInput(attrs={
                'class': 'form-control-file'
            }),
        }
    
class CalendarioAcademicoForm(forms.ModelForm):
    class Meta:
        model = CalendarioAcademico
        fields = ['descricao', 'tipo', 'data_inicio', 'data_fim']
        labels = {
            'descricao': 'Descrição do evento',
            'tipo': 'Tipo de evento',
            'data_inicio': 'Data de início',
            'data_fim': 'Data de término',
        }
        widgets = {
            'descricao': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex.: Provas Finais 2026.1',
            }),
            'tipo': forms.Select(attrs={'class': 'form-control'}),
            'data_inicio': forms.DateInput(attrs={
                'type': 'date',
                'class': 'form-control',
            }),
            'data_fim': forms.DateInput(attrs={
                'type': 'date',
                'class': 'form-control',
            }),
        }

class SetorForm(forms.ModelForm):
    class Meta:
        model = Setor
        fields = ['nome']
        labels = {'nome': 'Nome do setor'}
        widgets = {
            'nome': forms.TextInput(attrs={'placeholder': 'Ex: Biblioteca'}),
        }

    def clean_nome(self):
        nome = self.cleaned_data['nome'].strip()
        if Setor.objects.filter(nome__iexact=nome).exists():
            raise forms.ValidationError('Já existe um setor com esse nome.')
        return nome

class ProjetoForm(forms.ModelForm):
    responsaveis = forms.ModelMultipleChoiceField(
        queryset=Supervisor.objects.filter(ativo=True, setor__isnull=True).order_by('nome'),
        required=False,
        label='Responsáveis',
        help_text='Segure Ctrl (ou Cmd) para selecionar mais de um.',
    )

    class Meta:
        model = Projeto
        fields = [
            'nome', 'numero_edital', 'categoria', 'status_do_projeto',
            'quantidade_bolsistas_remunerados', 'carga_horaria_semanal',
            'data_inicio', 'data_fim', 'descricao',
        ]
        labels = {
            'nome': 'Nome do projeto',
            'numero_edital': 'Número do edital',
            'categoria': 'Categoria',
            'status_do_projeto': 'Status',
            'quantidade_bolsistas_remunerados': 'Bolsistas remunerados',
            'carga_horaria_semanal': 'Carga horária semanal',
            'data_inicio': 'Data de início',
            'data_fim': 'Data de fim',
            'descricao': 'Descrição',
        }
        widgets = {
            'data_inicio': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'data_fim': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'descricao': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Q(ativo=True, setor__isnull=True)
        if self.instance.pk:
            # mantém responsáveis atuais, mesmo inativos, para não perdê-los ao salvar
            qs |= Q(pk__in=self.instance.responsaveis.values_list('pk', flat=True))
            self.fields['responsaveis'].initial = self.instance.responsaveis.all()
        self.fields['responsaveis'].queryset = Supervisor.objects.filter(qs).order_by('nome')

    def clean(self):
        cleaned = super().clean()
        inicio = cleaned.get('data_inicio')
        fim = cleaned.get('data_fim')
        qtd = cleaned.get('quantidade_bolsistas_remunerados')
        carga = cleaned.get('carga_horaria_semanal')

        if inicio and fim and fim < inicio:
            self.add_error('data_fim', 'A data de fim deve ser igual ou posterior à data de início.')
        if qtd is not None and qtd < 0:
            self.add_error('quantidade_bolsistas_remunerados', 'Informe um valor igual ou maior que zero.')
        if carga is not None and carga <= 0:
            self.add_error('carga_horaria_semanal', 'A carga horária semanal deve ser maior que zero.')
        return cleaned

    def save(self, commit=True):
        projeto = super().save(commit=commit)
        if commit:
            projeto.responsaveis.set(self.cleaned_data['responsaveis'])
        return projeto