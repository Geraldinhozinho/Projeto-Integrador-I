from django import forms
from .models import Justificativa, ParticipacaoProjeto, Projeto, TarefaBolsista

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
        required=False,
        label='Motivo da Rejeição'
    )
    

class NovaTarefaForm(forms.ModelForm):
    def __init__(self, *args, bolsista=None, tipo=None, **kwargs):
        super().__init__(*args, **kwargs)

        # Bolsa: o projeto não será preenchido pelo formulário.
        if tipo == 'bolsa':
            self.fields['projeto'].required = False
            self.fields['projeto'].widget = forms.HiddenInput()

        # Projeto: mostrar somente os projetos em que o bolsista participa.
        elif tipo == 'projeto':
            self.fields['projeto'].required = True

            if bolsista:
                projetos_ids = ParticipacaoProjeto.objects.filter(
                    bolsista=bolsista,
                    ativo=True
                ).values_list('projeto_id', flat=True)

                self.fields['projeto'].queryset = Projeto.objects.filter(
                    id__in=projetos_ids
                )
            else:
                self.fields['projeto'].queryset = Projeto.objects.none()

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
            'descricao': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'data_limite': forms.DateTimeInput(attrs={
                'type': 'datetime-local',
                'class': 'form-control'
            }),
            'prioridade': forms.Select(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'anexo': forms.ClearableFileInput(attrs={'class': 'form-control-file'}),
        }


    
    
    
    
    
    