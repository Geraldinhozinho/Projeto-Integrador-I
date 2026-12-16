from django import forms
from django.utils import timezone
from django.db.models import Q
from .models import Justificativa, ParticipacaoProjeto, Projeto, TarefaBolsista, CalendarioAcademico, Setor, Supervisor, VinculoBolsistaBolsa, VinculoSupervisorProjeto, Bolsista, Bolsa
from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from django.contrib.auth import get_user_model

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
    
class EditarTarefaBolsaForm(forms.ModelForm):
    class Meta:
        model = TarefaBolsista
        fields = [
            'titulo',
            'descricao',
            'data_limite',
            'prioridade',
            'status',
            'anexo'
        ]

        labels = {
            'titulo': 'Título',
            'descricao': 'Descrição',
            'anexo': 'Anexo',
            'data_limite': 'Data Limite',
            'prioridade': 'Prioridade',
            'status': 'Status',
        }

        widgets = {
            'titulo': forms.TextInput(attrs={'class': 'form-control'}),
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
   
class EditarTarefaProjetoForm(forms.ModelForm):
    class Meta:
        model = TarefaBolsista
        fields = [
            'titulo',
            'descricao',
            'data_limite',
            'prioridade',
            'status',
            'anexo'
        ]

        labels = {
            'titulo': 'Título',
            'descricao': 'Descrição',
            'anexo': 'Anexo',
            'data_limite': 'Data Limite',
            'prioridade': 'Prioridade',
            'status': 'Status',
        }

        widgets = {
            'titulo': forms.TextInput(attrs={'class': 'form-control'}),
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
        queryset=Supervisor.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label='Responsáveis',
        help_text='Pesquise por nome ou matrícula e selecione os supervisores responsáveis.',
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
        qs = Q(ativo=True)
        if self.instance.pk:
            # Keep current assignees available in case they are now inactive.
            qs |= Q(pk__in=self.instance.responsaveis.values_list('pk', flat=True))
            self.fields['responsaveis'].initial = self.instance.responsaveis.all()
        self.fields['responsaveis'].queryset = Supervisor.objects.filter(qs).order_by('nome')
        self.fields['responsaveis'].label_from_instance = (
            lambda supervisor: f'{supervisor.nome} ({supervisor.matricula})'
        )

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

CLASSE = {'class': 'gerenciar-input'}


class NovoBolsistaForm(forms.Form):
    TIPO_VINCULO_CHOICES = [('BOLSA', 'Bolsa'), ('PROJETO', 'Projeto')]

    matricula = forms.IntegerField(
        label='Matrícula', min_value=1, widget=forms.NumberInput(attrs=CLASSE)
    )
    tipo_vinculo = forms.ChoiceField(
        label='Tipo de vínculo', choices=TIPO_VINCULO_CHOICES,
        widget=forms.Select(attrs=CLASSE)
    )
    bolsa = forms.ModelChoiceField(
        label='Bolsa', queryset=Bolsa.objects.none(), required=False,
        empty_label='Selecione a bolsa', widget=forms.Select(attrs=CLASSE)
    )
    setor = forms.ModelChoiceField(
        label='Setor do bolsista', queryset=Setor.objects.order_by('nome'), required=False,
        empty_label='Selecione o setor', widget=forms.Select(attrs=CLASSE)
    )
    projeto = forms.ModelChoiceField(
        label='Projeto', queryset=Projeto.objects.none(), required=False,
        empty_label='Selecione o projeto', widget=forms.Select(attrs=CLASSE)
    )
    tipo_participacao = forms.ChoiceField(
        label='Tipo de participação',
        choices=[('', 'Selecione')] + ParticipacaoProjeto.TIPO_CHOICES,
        required=False, widget=forms.Select(attrs=CLASSE)
    )
    data_inicio = forms.DateField(
        label='Data de início', initial=timezone.localdate,
        widget=forms.DateInput(format='%Y-%m-%d', attrs={**CLASSE, 'type': 'date'})
    )

    def __init__(self, *args, supervisor, **kwargs):
        super().__init__(*args, **kwargs)
        self.supervisor = supervisor

        # Só aparecem as bolsas e projetos que o supervisor gerencia
        if supervisor.is_supervisor_geral_bolsa:
            bolsas = Bolsa.objects.filter(ativo=True)
        elif supervisor.setor_id:
            bolsas = Bolsa.objects.filter(ativo=True, setores=supervisor.setor_id)
        else:
            bolsas = Bolsa.objects.none()
        self.fields['bolsa'].queryset = bolsas.order_by('titulo')

        if supervisor.is_supervisor_geral_projeto:
            projetos = Projeto.objects.all()
        else:
            projetos = Projeto.objects.filter(responsaveis=supervisor)
        self.fields['projeto'].queryset = projetos.filter(
            status_do_projeto='EM_ANDAMENTO'
        ).order_by('nome')

        # Supervisor comum já tem setor: ele é aplicado automaticamente
        if supervisor.setor_id:
            del self.fields['setor']

    def clean(self):
        cleaned = super().clean()
        matricula = cleaned.get('matricula')
        tipo = cleaned.get('tipo_vinculo')
        if not matricula or not tipo:
            return cleaned

        if Supervisor.objects.filter(matricula=matricula).exists():
            self.add_error('matricula', 'Esta matrícula pertence a um supervisor.')
            return cleaned

        bolsista = Bolsista.objects.filter(matricula=matricula).first()
        tem_principal = bool(bolsista) and (
            VinculoBolsistaBolsa.objects.filter(bolsista=bolsista, ativo=True).exists()
            or ParticipacaoProjeto.objects.filter(
                bolsista=bolsista, ativo=True, tipo='REMUNERADO'
            ).exists()
        )
        mensagem_principal = (
            'Este bolsista já possui bolsa ou participação remunerada ativa. '
            'Só é possível acrescentar participação voluntária em projeto.'
        )

        if tipo == 'BOLSA':
            if not cleaned.get('bolsa'):
                self.add_error('bolsa', 'Selecione a bolsa.')
            if 'setor' in self.fields and not cleaned.get('setor'):
                self.add_error('setor', 'Selecione o setor do bolsista.')
            if tem_principal:
                self.add_error(None, mensagem_principal)
        else:
            projeto = cleaned.get('projeto')
            participacao = cleaned.get('tipo_participacao')
            if not projeto:
                self.add_error('projeto', 'Selecione o projeto.')
            if not participacao:
                self.add_error('tipo_participacao', 'Informe se a participação é remunerada ou voluntária.')
            if projeto and bolsista and ParticipacaoProjeto.objects.filter(
                bolsista=bolsista, projeto=projeto, ativo=True
            ).exists():
                self.add_error('projeto', 'Este bolsista já participa deste projeto.')
            if participacao == 'REMUNERADO' and tem_principal:
                self.add_error(None, mensagem_principal)

        return cleaned

    @transaction.atomic
    def save(self):
        d = self.cleaned_data
        sup = self.supervisor

        bolsista = Bolsista.objects.filter(matricula=d['matricula']).first()
        criado = bolsista is None
        if criado:
            bolsista = Bolsista(matricula=d['matricula'], cadastrado_por=sup)
        bolsista.ativo = True

        if d['tipo_vinculo'] == 'BOLSA':
            setor = sup.setor if sup.setor_id else d.get('setor')
            if setor and not bolsista.setor_id:
                bolsista.setor = setor
        bolsista.save()

        if d['tipo_vinculo'] == 'BOLSA':
            VinculoBolsistaBolsa.objects.create(
                bolsista=bolsista, bolsa=d['bolsa'],
                data_inicio=d['data_inicio'], ativo=True,
            )
        else:
            ParticipacaoProjeto.objects.create(
                bolsista=bolsista, projeto=d['projeto'],
                tipo=d['tipo_participacao'],
                data_inicio=d['data_inicio'], ativo=True,
            )
        return bolsista, criado


class NovoSupervisorForm(forms.Form):
    """modo 'supervisores': geral de bolsa cria supervisor de setor.
    modo 'responsaveis': geral de projeto cria responsável de projeto."""

    matricula = forms.IntegerField(
        label='Matrícula', min_value=1, widget=forms.NumberInput(attrs=CLASSE)
    )
    setor = forms.ModelChoiceField(
        label='Setor', queryset=Setor.objects.order_by('nome'),
        empty_label='Selecione o setor', widget=forms.Select(attrs=CLASSE)
    )
    projeto = forms.ModelChoiceField(
        label='Projeto', queryset=Projeto.objects.none(),
        empty_label='Selecione o projeto', widget=forms.Select(attrs=CLASSE)
    )

    def __init__(self, *args, modo, **kwargs):
        super().__init__(*args, **kwargs)
        self.modo = modo
        if modo == 'supervisores':
            del self.fields['projeto']
        else:
            del self.fields['setor']
            self.fields['projeto'].queryset = Projeto.objects.filter(
                status_do_projeto='EM_ANDAMENTO'
            ).order_by('nome')

    def clean_matricula(self):
        matricula = self.cleaned_data['matricula']
        if Bolsista.objects.filter(matricula=matricula).exists():
            raise ValidationError('Esta matrícula pertence a um bolsista.')
        if self.modo == 'supervisores' and Supervisor.objects.filter(matricula=matricula).exists():
            raise ValidationError('Já existe um supervisor com esta matrícula.')
        return matricula

    def clean(self):
        cleaned = super().clean()
        projeto = cleaned.get('projeto')
        matricula = cleaned.get('matricula')
        if self.modo == 'responsaveis' and projeto and matricula:
            if VinculoSupervisorProjeto.objects.filter(
                supervisor__matricula=matricula, projeto=projeto
            ).exists():
                self.add_error('projeto', 'Este supervisor já é responsável por este projeto.')
        return cleaned

    @transaction.atomic
    def save(self):
        d = self.cleaned_data
        matricula = d['matricula']
        # nome/e-mail reais vêm do SUAP no primeiro acesso
        nome_provisorio = f'Supervisor {matricula}'

        if self.modo == 'supervisores':
            supervisor = Supervisor.objects.create(
                matricula=matricula, nome=nome_provisorio, ativo=True, setor=d['setor']
            )
            return supervisor, True

        supervisor = Supervisor.objects.filter(matricula=matricula).first()
        criado = supervisor is None
        if criado:
            supervisor = Supervisor.objects.create(
                matricula=matricula, nome=nome_provisorio, ativo=True
            )
        VinculoSupervisorProjeto.objects.create(supervisor=supervisor, projeto=d['projeto'])
        return supervisor, criado


def rotulo_bolsista(bolsistas):
    """Rótulo 'Nome (matrícula)' sem consultar o nome de cada bolsista individualmente."""
    nomes = dict(
        get_user_model().objects.filter(
            username__in=[str(b.matricula) for b in bolsistas]
        ).values_list('username', 'first_name')
    )
    return lambda bolsista: (
        f"{nomes.get(str(bolsista.matricula)) or 'Bolsista'} ({bolsista.matricula})"
    )


def bolsista_tem_principal(bolsista):
    return (
        VinculoBolsistaBolsa.objects.filter(bolsista=bolsista, ativo=True).exists()
        or ParticipacaoProjeto.objects.filter(
            bolsista=bolsista,
            ativo=True,
            tipo='REMUNERADO',
        ).exists()
    )


class NovaTarefaSupervisorForm(NovaTarefaForm):
    bolsista_destino = forms.ModelChoiceField(
        queryset=Bolsista.objects.none(),
        label='Bolsista responsável',
        empty_label='Selecione o bolsista',
        widget=forms.Select(attrs={'class': 'form-control'}),
    )

    def __init__(self, *args, bolsistas=None, **kwargs):
        super().__init__(*args, **kwargs)
        bolsistas = bolsistas if bolsistas is not None else Bolsista.objects.none()
        campo = self.fields['bolsista_destino']
        campo.queryset = bolsistas
        campo.label_from_instance = rotulo_bolsista(bolsistas)
        self.order_fields(['bolsista_destino'])


class VinculoBaseForm(forms.ModelForm):
    campo_origem = None

    def __init__(self, *args, objeto, supervisor, **kwargs):
        kwargs.setdefault('instance', self._meta.model(**{self.campo_origem: objeto}))
        super().__init__(*args, **kwargs)
        self.objeto = objeto

        bolsistas = self.bolsistas_disponiveis(objeto, supervisor)
        campo = self.fields['bolsista']
        campo.queryset = bolsistas
        campo.empty_label = 'Selecione o bolsista'
        campo.label_from_instance = rotulo_bolsista(bolsistas)
        self.fields['data_inicio'].initial = timezone.localdate

        for field in self.fields.values():
            field.widget.attrs.setdefault('class', CLASSE['class'])

    def clean(self):
        cleaned = super().clean()
        inicio, fim = cleaned.get('data_inicio'), cleaned.get('data_fim')
        if inicio and fim and fim < inicio:
            self.add_error('data_fim', 'A data de fim deve ser igual ou posterior à data de início.')
        return cleaned

    def _post_clean(self):
        if 'bolsista' in self.errors:
            return
        super()._post_clean()


class VinculoBolsaForm(VinculoBaseForm):
    campo_origem = 'bolsa'

    class Meta:
        model = VinculoBolsistaBolsa
        fields = ['bolsista', 'remuneracao', 'data_inicio', 'data_fim']
        labels = {
            'bolsista': 'Bolsista',
            'remuneracao': 'Remuneração (R$)',
            'data_inicio': 'Data de início',
            'data_fim': 'Data de fim',
        }
        help_texts = {'remuneracao': 'Deixe em branco para usar o valor da bolsa.'}
        widgets = {
            'remuneracao': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
            'data_inicio': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'data_fim': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
        }

    @staticmethod
    def bolsistas_disponiveis(bolsa, supervisor):
        com_bolsa = VinculoBolsistaBolsa.objects.filter(ativo=True).values('bolsista_id')
        remunerados = ParticipacaoProjeto.objects.filter(
            ativo=True,
            tipo='REMUNERADO',
        ).values('bolsista_id')
        qs = Bolsista.objects.filter(ativo=True).exclude(
            pk__in=com_bolsa
        ).exclude(pk__in=remunerados)
        if not supervisor.is_supervisor_geral_bolsa:
            qs = qs.filter(setor_id=supervisor.setor_id)
        return qs.order_by('matricula')


class ParticipacaoProjetoForm(VinculoBaseForm):
    campo_origem = 'projeto'

    class Meta:
        model = ParticipacaoProjeto
        fields = ['bolsista', 'tipo', 'remuneracao', 'data_inicio', 'data_fim']
        labels = {
            'bolsista': 'Bolsista',
            'tipo': 'Tipo de participação',
            'remuneracao': 'Remuneração (R$)',
            'data_inicio': 'Data de início',
            'data_fim': 'Data de fim',
        }
        help_texts = {'remuneracao': 'Só para participação remunerada.'}
        widgets = {
            'remuneracao': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
            'data_inicio': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'data_fim': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
        }

    @staticmethod
    def bolsistas_disponiveis(projeto, supervisor):
        no_projeto = ParticipacaoProjeto.objects.filter(
            projeto=projeto,
            ativo=True,
        ).values('bolsista_id')
        return Bolsista.objects.filter(ativo=True).exclude(
            pk__in=no_projeto
        ).order_by('matricula')

    def clean(self):
        cleaned = super().clean()
        tipo, bolsista = cleaned.get('tipo'), cleaned.get('bolsista')

        if tipo == 'VOLUNTARIO':
            cleaned['remuneracao'] = None
        elif tipo == 'REMUNERADO':
            if bolsista and bolsista_tem_principal(bolsista):
                self.add_error(
                    None,
                    'Este bolsista já possui bolsa ou participação remunerada ativa. '
                    'Só é possível acrescentar participação voluntária.',
                )
            vagas = self.objeto.quantidade_bolsistas_remunerados
            ocupadas = self.objeto.participacoes.filter(
                tipo='REMUNERADO',
                ativo=True,
            ).count()
            if ocupadas >= vagas:
                self.add_error(
                    'tipo',
                    f'Todas as vagas remuneradas do projeto estão ocupadas ({ocupadas} de {vagas}).',
                )
        return cleaned

