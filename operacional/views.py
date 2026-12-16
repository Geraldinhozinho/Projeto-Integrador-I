from django.db.models import Max, Q, Count
from django.http import JsonResponse, HttpResponse, Http404
from django.utils.functional import cached_property

from django.template.loader import render_to_string
from django.shortcuts import render, redirect, get_object_or_404

from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_POST
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth import get_user_model
from django.urls import reverse, reverse_lazy
from django.conf import settings
from django.db.models import Exists, OuterRef

from django.contrib import messages
from django.contrib.staticfiles import finders

from datetime import date, datetime, timedelta, time
from collections import defaultdict
from io import BytesIO
from xhtml2pdf import pisa
from pathlib import Path

import json
import calendar
import holidays

from django.views.generic import CreateView, RedirectView, TemplateView, ListView, DetailView, View, UpdateView, FormView


from .models import (Bolsa, Bolsista, AgendaSupervisor, AgendaBolsista, Frequencia, Justificativa, Supervisor, Setor, Projeto, TarefaBolsista, CalendarioAcademico, ParticipacaoProjeto, VinculoBolsistaBolsa, Aviso, AvisoVisualizacao)

from .forms import CalendarioAcademicoForm, EditarTarefaProjetoForm, JustificativaForm, JustificativaAcaoForm, NovaTarefaForm, EditarTarefaBolsaForm, SetorForm, ProjetoForm, NovoBolsistaForm, NovoSupervisorForm, NovaTarefaSupervisorForm, VinculoBolsaForm, ParticipacaoProjetoForm
from .mixins import LoginNecessarioMixin

from .utils.utils import calcular_distancia_km

try:
    from .utils.qrcode_service import gerar_token_qr, validar_token_qr, gerar_imagem_qr
except ImportError:
    def gerar_token_qr(): return "TOKEN_TESTE"
    def validar_token_qr(t): return True
    def gerar_imagem_qr(t): return ""

MESES = ['', 'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro']

class SupervisorGeralNecessarioMixin:
    def dispatch(self, request, *args, **kwargs):
        if (
            not request.user.is_authenticated
            or request.session.get('tipo_usuario') != 'supervisor'
            or not request.session.get('usuario_id')
        ):
            return redirect('users:login')

        supervisor = Supervisor.objects.filter(
            pk=request.session.get('usuario_id')
        ).first()
        if not supervisor or not (
            supervisor.is_supervisor_geral_bolsa
            or supervisor.is_supervisor_geral_projeto
        ):
            messages.error(request, 'Apenas supervisores gerais podem acessar o calendário acadêmico.')
            return redirect('operacional:index')

        return super().dispatch(request, *args, **kwargs)


# VIEWS PÚBLICAS E LISTAGENS
class IndexView(TemplateView):
    template_name = "operacional/index.html"


class CalendarioAcademicoView(SupervisorGeralNecessarioMixin, ListView):
    model = CalendarioAcademico
    template_name = 'operacional/calendario_academico.html'
    context_object_name = 'eventos'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['is_supervisor_geral'] = True
        return context


class CriarEventoAcademicoView(SupervisorGeralNecessarioMixin, CreateView):
    model = CalendarioAcademico
    form_class = CalendarioAcademicoForm
    template_name = 'operacional/criar_evento_academico.html'
    success_url = reverse_lazy('operacional:calendario_academico')

    def form_valid(self, form):
        messages.success(self.request, 'Evento acadêmico cadastrado com sucesso.')
        return super().form_valid(form)


class RedirecionamentoView(RedirectView):
    url = reverse_lazy('users:login')

class BolsistasListView(ListView):
    model = Bolsista
    template_name = 'operacional/bolsistas.html'
    context_object_name = 'bolsistas'

class BolsasListView(ListView):
    model = Bolsa
    template_name = 'operacional/bolsas.html'
    context_object_name = 'bolsas'

class AgendasListView(View):
    template_name = 'operacional/agendas.html'
    
    def get(self, request):
        agendas_bolsista = AgendaBolsista.objects.all().order_by('-data')
        agendas_supervisor = AgendaSupervisor.objects.all().order_by('-data')
        
        return render(request, self.template_name, {
            'agendas_bolsista': agendas_bolsista,
            'agendas_supervisor': agendas_supervisor,
        })


# FUNÇÕES AUXILIARES
def calcular_dias_uteis_mes(ano, mes):
    dias_uteis = 0
    cal = calendar.monthcalendar(ano, mes)
    for semana in cal:
        for dia in semana:
            if dia != 0: 
                data_obj = date(ano, mes, dia)
                if data_obj.weekday() < 5:  
                    dias_uteis += 1
    return dias_uteis

def _status_para(obs):
    return 'Fim de semana' if obs == 'Fim de semana' else 'Concluida'

def preencher_dias_retroativos(bolsista_id, data_referencia):
    ano, mes = data_referencia.year, data_referencia.month
    ontem = data_referencia - timedelta(days=1)

    ultimo = ontem.day if ontem.month == mes else 0
    dias_passados = [date(ano, mes, d) for d in range(1, ultimo + 1)]
    if not dias_passados:
        return

    sem_expediente = observacoes_do_mes(ano, mes)

    existentes = set(
        Frequencia.objects.filter(bolsista_id=bolsista_id, data__in=dias_passados)
        .values_list('data', flat=True)
    )

    novos = []
    for dia in dias_passados:
        if dia in existentes:
            continue
        obs = sem_expediente.get(dia)   
        novos.append(Frequencia(
            bolsista_id=bolsista_id,
            data=dia,
            status=_status_para(obs) if obs else 'FALTA',
            observacao=obs,
        ))
    Frequencia.objects.bulk_create(novos)
    
    for obs in set(sem_expediente.values()):
        datas = [d for d in dias_passados if sem_expediente.get(d) == obs]
        if not datas:
            continue
        Frequencia.objects.filter(
            Q(observacao__isnull=True)
            | Q(observacao='')
            | Q(observacao__startswith='Ausência')
            | Q(observacao='Fim de Semana'),
            bolsista_id=bolsista_id,
            data__in=datas,
            hora_entrada__isnull=True,
            status__in=['FALTA', 'Falta', 'FIM_DE_SEMANA', 'Concluida'],
        ).update(status=_status_para(obs), observacao=obs)

def atualizar_status_tarefas(bolsista_id=None):
    tarefas = TarefaBolsista.objects.filter(
        status='EM_ANDAMENTO',
        data_limite__lte=timezone.now()
    )
    if bolsista_id:
        tarefas = tarefas.filter(bolsista_id=bolsista_id)
    tarefas.update(status='PENDENTE')

def observacoes_do_mes(ano, mes):
    """{data: código} dos dias especiais: FIM_DE_SEMANA, evento do calendário ou FERIADO."""
    total_dias = calendar.monthrange(ano, mes)[1]
    eventos = list(CalendarioAcademico.objects.filter(
        data_inicio__lte=date(ano, mes, total_dias),
        data_fim__gte=date(ano, mes, 1),
    ))
    feriados = holidays.Brazil(subdiv='RN', years=ano)

    resultado = {}
    for dia in range(1, total_dias + 1):
        d = date(ano, mes, dia)
        if d.weekday() >= 5:
            resultado[d] = 'FIM_DE_SEMANA'
            continue
        evento = next((e for e in eventos if e.data_inicio <= d <= e.data_fim), None)
        if evento:
            resultado[d] = evento.tipo
        elif d in feriados:
            resultado[d] = 'FERIADO'
    return resultado

def _status_para(obs):
    return 'FIM_DE_SEMANA' if obs == 'FIM_DE_SEMANA' else 'SEM_EXPEDIENTE'

def calcular_dias_uteis_mes(ano, mes):
    """Dias letivos do mês: desconta fins de semana, feriados, recesso e provas finais."""
    total = calendar.monthrange(ano, mes)[1]
    return total - len(observacoes_do_mes(ano, mes))

def preencher_dias_retroativos(bolsista_id, data_referencia):
    ano, mes = data_referencia.year, data_referencia.month
    ontem = data_referencia - timedelta(days=1)

    ultimo = ontem.day if ontem.month == mes else 0
    dias_passados = [date(ano, mes, d) for d in range(1, ultimo + 1)]
    if not dias_passados:
        return

    dias_especiais = observacoes_do_mes(ano, mes)

    existentes = set(
        Frequencia.objects.filter(bolsista_id=bolsista_id, data__in=dias_passados)
        .values_list('data', flat=True)
    )
    novos = []
    for dia in dias_passados:
        if dia in existentes:
            continue
        obs = dias_especiais.get(dia)
        novos.append(Frequencia(
            bolsista_id=bolsista_id,
            data=dia,
            status='' if obs else 'FALTA',
            observacao=obs,
        ))
    Frequencia.objects.bulk_create(novos)

    for obs in set(dias_especiais.values()):
        datas = [d for d in dias_passados if dias_especiais.get(d) == obs]
        if not datas:
            continue
        Frequencia.objects.filter(
            Q(observacao__isnull=True)
            | Q(observacao='')
            | Q(observacao__startswith='Ausência')
            | Q(observacao='Fim de Semana'),
            bolsista_id=bolsista_id,
            data__in=datas,
            hora_entrada__isnull=True,
            status__in=['FALTA', 'Falta', 'Concluida'],
        ).update(status='', observacao=obs)

def link_callback(uri, rel):
    """Resolve /static/... para o caminho real no disco."""
    if uri.startswith(settings.STATIC_URL):
        caminho = finders.find(uri.replace(settings.STATIC_URL, '', 1))
        if caminho:
            return caminho
    return uri

def gerar_pdf_frequencia(request, bolsista_id, mes, ano):
    bolsista = get_object_or_404(Bolsista, pk=bolsista_id)
    participacaoProjeto = ParticipacaoProjeto.objects.filter(bolsista=bolsista).first()
    vinculo = VinculoBolsistaBolsa.objects.filter(bolsista=bolsista).first()

    vinculoBolsista = None
    projetoBolsista = None
    if vinculo and vinculo.ativo == True:
        vinculoBolsista = vinculo.bolsa
    elif participacaoProjeto and participacaoProjeto.ativo == True:
        projetoBolsista = participacaoProjeto.projeto
    

    freqs = Frequencia.objects.filter(
        bolsista=bolsista, data__year=ano, data__month=mes
    ).select_related('bolsa', 'projeto')

    if request.GET.get('bolsa'):
        freqs = freqs.filter(bolsa_id=request.GET['bolsa'])
    elif request.GET.get('projeto'):
        freqs = freqs.filter(projeto_id=request.GET['projeto'])

    registro_projeto = freqs.filter(projeto__isnull=False).first()
    projeto = registro_projeto.projeto if registro_projeto else None

    if projeto:
        supervisores = projeto.responsaveis.filter(ativo=True)
    elif bolsista.setor_id:
        supervisores = Supervisor.objects.filter(setor=bolsista.setor, ativo=True)
    else:
        supervisores = Supervisor.objects.none()
    supervisor_nome = ', '.join(s.nome for s in supervisores)

    por_dia = {}
    for f in freqs:
        atual = por_dia.get(f.data.day)
        if atual is None or (not atual.hora_entrada and f.hora_entrada):
            por_dia[f.data.day] = f

    observacoes = observacoes_do_mes(ano, mes)

    linhas = []
    for dia in range(1, calendar.monthrange(ano, mes)[1] + 1):
        d = date(ano, mes, dia)
        registro = por_dia.get(dia)
        entrada = registro.hora_entrada if registro else None
        saida = registro.hora_saida if registro else None
        obs_dia = observacoes.get(d)

        rotulo = ''
        if not entrada and obs_dia:
            if obs_dia == 'FIM_DE_SEMANA':
                rotulo = 'Domingo' if d.weekday() == 6 else 'Sábado'
            else:
                rotulo = NOMES_OBSERVACAO.get(obs_dia, obs_dia)

        observacao = ''
        if registro and registro.observacao and not rotulo:
            observacao = registro.get_observacao_display()

        linhas.append({
            'dia': dia,
            'rotulo': rotulo,
            'entrada': entrada,
            'saida': saida,
            'observacao': observacao,
        })

    css = Path(finders.find('operacional/css/pdf_folha.css')).read_text(encoding='utf-8')
    logo = finders.find('operacional/img/IFRN - Logo_Color Hor Compl.png')

    context = {
        'css': css,
        'logo_path': logo,
        'bolsista': bolsista,
        'supervisor_nome': supervisor_nome,
        'nome_mes': MESES[mes],
        'ano': ano,
        'linhas': linhas,
        'vinculoBolsista': vinculoBolsista,
        'projetoBolsista': projetoBolsista,
    }

    html_string = render_to_string('operacional/pdf_folha.html', context)

    resultado = BytesIO()
    pdf = pisa.pisaDocument(
        BytesIO(html_string.encode('UTF-8')), resultado, link_callback=link_callback
    )

    if not pdf.err:
        response = HttpResponse(resultado.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="Frequencia_{mes}_{ano}.pdf"'
        return response

    return HttpResponse('Erro ao gerar PDF', status=500)

NOMES_OBSERVACAO = dict(Frequencia.OBSERVACAO_CHOICES)

def supervisor_pode_gerenciar(supervisor, tipo, objeto):
    """Quem pode adicionar bolsistas e criar tarefas num projeto ou bolsa."""
    if tipo == 'projeto':
        return (
            supervisor.is_supervisor_geral_projeto
            or objeto.responsaveis.filter(pk=supervisor.pk).exists()
        )
    if tipo == 'bolsa':
        if supervisor.is_supervisor_geral_bolsa:
            return True
        return bool(supervisor.setor_id) and objeto.setores.filter(pk=supervisor.setor_id).exists()
    return False

def url_detalhes_tarefas(tipo, objeto_id):
    return reverse('operacional:detalhes_minhas_tarefas', kwargs={'objeto_id': objeto_id}) + f'?tipo={tipo}'


# FREQUÊNCIA
class FrequenciaView(LoginNecessarioMixin, View):
    template_name = 'operacional/frequencia.html'
    
    def get(self, request):
        usuario_id = request.session.get('usuario_id')
        tipo_usuario = request.session.get('tipo_usuario')
        
        if tipo_usuario != 'bolsista':
            return redirect('operacional:meus_bolsistas')  

        hoje = timezone.localtime(timezone.now()).date()
        primeiro_dia = hoje.replace(day=1)
        ultimo_dia = hoje.replace(day=calendar.monthrange(hoje.year, hoje.month)[1])
        intervalo_mes = [primeiro_dia, ultimo_dia]
        
        preencher_dias_retroativos(usuario_id, hoje)

        frequencias = Frequencia.objects.filter(
            bolsista__id=usuario_id,
            data__range=intervalo_mes
        ).order_by('-data', '-hora_entrada')
        
        ultima_frequencia = frequencias.filter(status='CONCLUIDA').first()
        registro_hoje_em_aberto = frequencias.filter(data=hoje, status='EM_ABERTO').first()
        
        registro_hoje_concluido = frequencias.filter(data=hoje, status='CONCLUIDA').first()
        
        justificativa_pendente_hoje = Justificativa.objects.filter(bolsista_id=usuario_id, data_inicio__lte=hoje, data_final__gte=hoje,status='PENDENTE').exists()
        
        dias_uteis_reais = calcular_dias_uteis_mes(hoje.year, hoje.month)
        bolsista = get_object_or_404(Bolsista, id=usuario_id)

        tem_bolsa = VinculoBolsistaBolsa.objects.filter(bolsista=bolsista, ativo=True).exists()
        tem_projeto = ParticipacaoProjeto.objects.filter(bolsista=bolsista, ativo=True).exists()
        apenas_bolsa = tem_bolsa and not tem_projeto

        justificativas_do_mes = Justificativa.objects.filter(bolsista=bolsista, data_inicio__lte=ultimo_dia, data_final__gte=primeiro_dia).select_related('frequencia')
        
        datas_com_justificativa = {}
        for j in justificativas_do_mes:
            if j.frequencia:  
                data_atual = j.data_inicio
                while data_atual <= j.data_final:
                    datas_com_justificativa[data_atual] = j.frequencia.pk  
                    data_atual += timedelta(days=1)

        context = {
            'frequencias': frequencias,
            'assinatura_disponivel': False,
            'ultima_frequencia': ultima_frequencia,
            'registro_hoje_em_aberto': registro_hoje_em_aberto,
            'registro_hoje_concluido': registro_hoje_concluido,  
            'justificativa_pendente_hoje': justificativa_pendente_hoje, 
            'resumo': {
                'dias_previstos': dias_uteis_reais,  
                'presencas': frequencias.filter(status='CONCLUIDA').count(),
                'faltas': frequencias.filter(status='FALTA').count(),
            },
            'is_supervisor': False,
            'bolsista_matricula': bolsista.matricula,
            'datas_com_justificativa': datas_com_justificativa,
            'apenas_bolsa': apenas_bolsa,
        }
        return render(request, self.template_name, context)
    
class FrequenciaBolsistaEspecificoView(LoginNecessarioMixin, View):
    template_name = 'operacional/frequencia.html'
    
    def get(self, request, bolsista_id):
        if request.session.get('tipo_usuario') != 'supervisor':
            return redirect('operacional:frequencia')  
            
        bolsista = get_object_or_404(Bolsista, id=bolsista_id)
        hoje = timezone.localtime(timezone.now()).date()  
        
        primeiro_dia = hoje.replace(day=1)
        ultimo_dia = hoje.replace(day=calendar.monthrange(hoje.year, hoje.month)[1])
        intervalo_mes = [primeiro_dia, ultimo_dia]
        
        frequencias = Frequencia.objects.filter(
            bolsista=bolsista,
            data__range=intervalo_mes
        ).order_by('-data', '-hora_entrada')
        
        ultima_frequencia = frequencias.filter(status='CONCLUIDA').first()
        
        registro_hoje_em_aberto = frequencias.filter(data=hoje, status='EM_ABERTO').first()

        tem_bolsa = VinculoBolsistaBolsa.objects.filter(bolsista=bolsista, ativo=True).exists()
        tem_projeto = ParticipacaoProjeto.objects.filter(bolsista=bolsista, ativo=True).exists()
        apenas_bolsa = tem_bolsa and not tem_projeto
        
        justificativas_do_mes = Justificativa.objects.filter(
            bolsista=bolsista,
            data_inicio__lte=ultimo_dia,
            data_final__gte=primeiro_dia
        ).select_related('frequencia')
        
        datas_com_justificativa = {}
        for j in justificativas_do_mes:
            if j.frequencia:  
                data_atual = j.data_inicio
                while data_atual <= j.data_final:
                    datas_com_justificativa[data_atual] = j.frequencia.pk  
                    data_atual += timedelta(days=1)
        
        context = {
            'frequencias': frequencias,
            'assinatura_disponivel': False,
            'ultima_frequencia': ultima_frequencia, 
            'registro_hoje_em_aberto': registro_hoje_em_aberto, 
            'resumo': {
                'dias_previstos': calcular_dias_uteis_mes(hoje.year, hoje.month),
                'presencas': frequencias.filter(status='CONCLUIDA').count(),
                'faltas': frequencias.filter(status='FALTA').count(),
            },
            'bolsista_selecionado': bolsista,
            'is_supervisor': True,
            'datas_com_justificativa': datas_com_justificativa,  
            'apenas_bolsa': apenas_bolsa,
        }
        return render(request, self.template_name, context)

# REGISTRO DE PONTO
class RegistrarEntradaView(LoginNecessarioMixin, View):
    @method_decorator(require_POST)
    def post(self, request):
        usuario_id = request.session.get('usuario_id')
        tipo_usuario = request.session.get('tipo_usuario')
        
        if tipo_usuario != 'bolsista':
            return redirect('users:login')
        
        bolsista = get_object_or_404(Bolsista, id=usuario_id)
        freq = Frequencia()
        freq.registrar_frequencia(bolsista, origem=None, token='') 
        return redirect('operacional:frequencia')  

class RegistrarSaidaView(LoginNecessarioMixin, View):
    @method_decorator(require_POST)
    def post(self, request):
        usuario_id = request.session.get('usuario_id')
        tipo_usuario = request.session.get('tipo_usuario')
        
        if tipo_usuario != 'bolsista':
            return redirect('users:login')
        
        bolsista = get_object_or_404(Bolsista, id=usuario_id)
        freq = Frequencia()
        freq.registrar_frequencia(bolsista, origem=None, token='')
        return redirect('operacional:frequencia')  

# SUPERVISOR
class MeusBolsistasView(LoginNecessarioMixin, View):
    template_name = 'operacional/meus_bolsistas.html'
    
    def get(self, request):
        usuario_id = request.session.get('usuario_id')
        tipo_usuario = request.session.get('tipo_usuario')
        
        if tipo_usuario != 'supervisor':
            messages.error(request, 'Acesso restrito a supervisores.')
            return redirect('operacional:frequencia')  
        
        try:
            supervisor_logado = Supervisor.objects.get(id=usuario_id)
        except Supervisor.DoesNotExist:
            messages.error(request, 'Supervisor não encontrado no sistema.')
            return redirect('users:login')
        
        bolsistas = bolsistas_do_supervisor(supervisor_logado)        
        hoje = timezone.localtime(timezone.now()).date()
        mes_atual = timezone.localtime(timezone.now())
        
        primeiro_dia = mes_atual.replace(day=1)
        ultimo_dia = mes_atual.replace(day=calendar.monthrange(mes_atual.year, mes_atual.month)[1])
        
        bolsistas_enriquecidos = []
        total_justificativas_pendentes = 0
        
        for bolsista in bolsistas:
            justificativas_pendentes = Justificativa.objects.filter(bolsista=bolsista, status='PENDENTE').count()
            total_justificativas_pendentes += justificativas_pendentes
            
            bolsistas_enriquecidos.append({
                'bolsista': bolsista,
                'registro_hoje': Frequencia.objects.filter(bolsista=bolsista, data=hoje).first(),
                'faltas_mes': Frequencia.objects.filter(
                    bolsista=bolsista,
                    data__range=[primeiro_dia.date(), ultimo_dia.date()],
                    status='FALTA'
                ).count(),
                'justificativas_pendentes': justificativas_pendentes,
            })

        return render(request, self.template_name, {
            'bolsistas_enriquecidos': bolsistas_enriquecidos,
            'total_bolsistas': len(bolsistas_enriquecidos),
            'total_justificativas_pendentes': total_justificativas_pendentes,
            'supervisor_logado': supervisor_logado,
        })

# CRIAR JUSTIFICATIVAS
class CriarJustificativaView(LoginNecessarioMixin, View):
    template_name = 'operacional/criar_justificativa.html'
    
    def get(self, request, frequencia_pk=None):
        frequencia_obj = None
        if frequencia_pk:
            usuario_id = request.session.get('usuario_id')
            frequencia_obj = get_object_or_404(Frequencia, pk=frequencia_pk, bolsista_id=usuario_id)
        
        data_inicio_str = request.GET.get('data_inicio')
        data_final_str = request.GET.get('data_final')
        
        initial = {}
        if data_inicio_str:
            initial['data_inicio'] = data_inicio_str
        if data_final_str:
            initial['data_final'] = data_final_str
            
        form = JustificativaForm(initial=initial)
        
        return render(request, self.template_name, {
            'form': form,
            'frequencia': frequencia_obj,
        })

    def post(self, request, frequencia_pk=None):
        form = JustificativaForm(request.POST, request.FILES)
        
        if form.is_valid():
            usuario_id = request.session.get('usuario_id')
            bolsista = get_object_or_404(Bolsista, id=usuario_id)
            data_inicio = form.cleaned_data['data_inicio']
            data_final = form.cleaned_data['data_final']
            
            from datetime import timedelta
            
            data_atual = data_inicio
            primeira_freq = None
            
            while data_atual <= data_final:
                if data_atual.weekday() < 5: 
                    freq, created = Frequencia.objects.get_or_create(
                        bolsista=bolsista,
                        data=data_atual,
                        defaults={'status': 'FALTA', 'observacao': 'JUSTIFICADA'}
                    )
                    if not created:
                        if freq.status == 'FALTA' and freq.observacao in [None, '', 'JUSTIFICADA']:
                            freq.observacao = 'JUSTIFICADA'
                            freq.save()
                    
                    if primeira_freq is None:
                        primeira_freq = freq
                
                data_atual += timedelta(days=1)
            
            try:
                justificativa = Justificativa.objects.create(
                    bolsista=bolsista,
                    frequencia=primeira_freq, 
                    data_inicio=data_inicio,
                    data_final=data_final,
                    motivo=form.cleaned_data['motivo'],
                    informacao_complementar=form.cleaned_data.get('informacao_complementar', ''),
                    status='PENDENTE' 
                )
                
                if form.cleaned_data.get('anexo'):
                    justificativa.anexo = form.cleaned_data['anexo']
                    justificativa.save()
                
                messages.success(request, f'Nova justificativa enviada para o período de {data_inicio.strftime("%d/%m")} a {data_final.strftime("%d/%m")}.')
                return redirect('operacional:frequencia')
                
            except Exception as e:
                messages.error(request, f'Erro ao criar justificativa: {str(e)}')
                return render(request, self.template_name, {'form': form})
        
        messages.error(request, 'Por favor, corrija os erros no formulário.')
        return render(request, self.template_name, {'form': form})
  
# VER JUSTIFICATIVAS  
class VerJustificativaView(LoginNecessarioMixin, View):
    template_name = 'operacional/ver_justificativa.html'
    
    def get(self, request, frequencia_pk):
        frequencia = get_object_or_404(Frequencia, pk=frequencia_pk)
        
        justificativa = Justificativa.objects.filter(
            frequencia=frequencia,
            status='PENDENTE'
        ).first()
        
        if not justificativa:
            justificativa = Justificativa.objects.filter(
                frequencia=frequencia
            ).order_by('-id').first()

        if not justificativa:
            messages.error(request, 'Nenhuma justificativa encontrada para este registro.')
            return redirect('operacional:frequencia')  
        
        return render(request, self.template_name, {
            'justificativa': justificativa,
            'bolsista': justificativa.bolsista,
            'is_supervisor': request.session.get('tipo_usuario') == 'supervisor',
            'acao_form': JustificativaAcaoForm(),
            'url_origem': request.META.get('HTTP_REFERER', '/clockif/frequencia/'), 
        })
    
# LISTAR JUSTIFICATIVAS
class ListaJustificativasBolsistaView(LoginNecessarioMixin, View):
    template_name = 'operacional/lista_justificativas_bolsista.html'
    
    def get(self, request, bolsista_id):
        if request.session.get('tipo_usuario') != 'supervisor':
            return redirect('operacional:frequencia')  
        
        bolsista = get_object_or_404(Bolsista, id=bolsista_id)
        justificativas = Justificativa.objects.filter(bolsista=bolsista).select_related('frequencia').order_by('-data_inicio')
        
        return render(request, self.template_name, {
            'bolsista': bolsista,
            'justificativas': justificativas,
            'total_justificativas': justificativas.count(),
            'pendentes': justificativas.filter(status='PENDENTE').count(),
            'aprovadas': justificativas.filter(status='APROVADA').count(),
            'rejeitadas': justificativas.filter(status='REJEITADA').count(),
        })

# LISTAR JUSTIFICATIVAS SUPERVISOR
class ListaJustificativasSupervisorView(LoginNecessarioMixin, View):
    template_name = 'operacional/lista_justificativas_supervisor.html'
    
    def get(self, request):
        if request.session.get('tipo_usuario') != 'supervisor':
            return redirect('operacional:frequencia') 
        
        justificativas = Justificativa.objects.select_related('bolsista', 'frequencia').all()
        status_filtro = request.GET.get('status', 'PENDENTE')
        
        if status_filtro != 'TODAS':
            justificativas = justificativas.filter(status=status_filtro)
        
        return render(request, self.template_name, {
            'justificativas': justificativas.order_by('-data_inicio'),
            'status_filtro': status_filtro,
        })

# APROVAR OU REJEITAR JUSTIFICATIVAS
class AprovarRejeitarJustificativaView(LoginNecessarioMixin, View):
    @method_decorator(require_POST)
    def post(self, request, justificativa_pk):
        if request.session.get('tipo_usuario') != 'supervisor':
            messages.error(request, 'Acesso restrito a supervisores.')
            return redirect('operacional:lista_justificativas_supervisor')  
        
        justificativa = get_object_or_404(Justificativa, pk=justificativa_pk)
        acao = request.POST.get('acao')
        
        from datetime import timedelta
        
        if acao == 'aprovar':
            justificativa.status = 'APROVADA'
            justificativa.save()
            
            data_atual = justificativa.data_inicio
            while data_atual <= justificativa.data_final:
                if data_atual.weekday() < 5: 
                    Frequencia.objects.filter(
                        bolsista=justificativa.bolsista,
                        data=data_atual
                    ).update(status='JUSTIFICADA', observacao='Justificativa aprovada')
                data_atual += timedelta(days=1)
                
            messages.success(request, f'Justificativa de {justificativa.bolsista.nome} aprovada.')
            
        elif acao == 'rejeitar':
            justificativa.status = 'REJEITADA'
            motivo_rejeicao = request.POST.get('motivo_rejeicao', '')
            if motivo_rejeicao:
                justificativa.descricao = motivo_rejeicao 
                justificativa.save()
            
            data_atual = justificativa.data_inicio
            while data_atual <= justificativa.data_final:
                if data_atual.weekday() < 5:
                    Frequencia.objects.filter(
                        bolsista=justificativa.bolsista,
                        data=data_atual
                    ).update(
                        status='FALTA', 
                        observacao=f'Justificativa indeferida'
                    )
                data_atual += timedelta(days=1)
                
            messages.warning(request, f'Justificativa de {justificativa.bolsista.nome} rejeitada.')
        
        return redirect('operacional:lista_justificativas_bolsista', bolsista_id=justificativa.bolsista.id)  
    
# QR CODE   
class MonitorQRCodeView(TemplateView):
    template_name = 'operacional/monitor_qrcode.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        token = gerar_token_qr()
        context['qr_base64'] = gerar_imagem_qr(token)
        context['token'] = token
        return context

# REGISTRAR PONTO VIA QR CODE
class RegistrarPontoQRView(LoginNecessarioMixin, View):
    @method_decorator(require_POST)
    def post(self, request):
        try:
            data = json.loads(request.body)
            token = data.get('token') 
            matricula = str(request.user.username).strip() 

            lat_usuario = data.get('latitude')
            lon_usuario = data.get('longitude')

            if not token or not validar_token_qr(token):
                return JsonResponse({'sucesso': False, 'mensagem': 'QR Code expirado ou inválido.'}, status=400)
            
            IFRN_LAT = -6.146033783335836
            IFRN_LON = -38.204406642013566
            MAX_DISTANCIA_KM = 5.0

            if lat_usuario is None or lon_usuario is None:
                return JsonResponse({'sucesso': False, 'mensagem': 'Localização não fornecida.'}, status=400)

            distancia = calcular_distancia_km(float(lat_usuario), float(lon_usuario), IFRN_LAT, IFRN_LON)
            
            if distancia > MAX_DISTANCIA_KM:
                return JsonResponse({'sucesso': False, 'mensagem': f'Você está a {distancia:.1f}km do campus.'}, status=403)

            bolsista = get_object_or_404(Bolsista, matricula=matricula)
            freq = Frequencia()
            freq_obj, mensagem = freq.registrar_frequencia(bolsista, origem=None, token=token) 

            if freq_obj is None:
                return JsonResponse({'sucesso': False, 'mensagem': mensagem}, status=400)

            return JsonResponse({'sucesso': True, 'mensagem': mensagem, 'bolsista': bolsista.nome, 'status': freq_obj.status})
            
        except Exception as e:
            return JsonResponse({'sucesso': False, 'mensagem': f'Erro: {str(e)}'}, status=500)

class AutenticarPontoView(LoginRequiredMixin, TemplateView):
    template_name = 'operacional/autenticar_ponto.html'
    
    # Define qual URL usar se o usuário não estiver logado
    # O Django vai adicionar automaticamente ?next=/clockif/autenticar-ponto/?token=XYZ
    login_url = 'users:login' 
    
    def get(self, request, *args, **kwargs):
        token = request.GET.get('token')
        
        if not token or not validar_token_qr(token):
            messages.error(request, 'QR Code inválido ou expirado.')
            return redirect('users:login')
            
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['token'] = self.request.GET.get('token')
        context['matricula'] = self.request.user.username 
        return context
    

# COMPROVANTES E RELATÓRIOS
class ComprovantesMensaisView(LoginNecessarioMixin, View):
    template_name = 'operacional/comprovantes_mensais.html'
    
    def get(self, request, bolsista_id=None):
        usuario_id = request.session.get('usuario_id')
        tipo_usuario = request.session.get('tipo_usuario')

        if tipo_usuario == 'bolsista':
            bolsista = get_object_or_404(Bolsista, id=usuario_id)
        elif tipo_usuario == 'supervisor':
            if bolsista_id is None:
                return render(request, 'operacional/selecionar_bolsista_comprovantes.html', {
                    'bolsistas': Bolsista.objects.all().order_by('matricula')
                })
            bolsista = get_object_or_404(Bolsista, id=bolsista_id)
        else:
            return redirect('users:login')

        hoje = timezone.localdate()

        frequencias = (
            Frequencia.objects.filter(bolsista=bolsista, data__lte=hoje)
            .values('data__year', 'data__month')
            .annotate(ultima_data=Max('data'))
            .order_by('-data__year', '-data__month')
        )
        meses = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro']

        comprovantes = [{
            'id': index,
            'ano': registro['data__year'],
            'mes': meses[registro['data__month'] - 1],
            'numero_mes': registro['data__month'],
            'programa': 'Apoio à Formação Estudantil (PF)',
            'tipo': 'Folha de Frequência',
            'ultima_atualizacao': registro['ultima_data'],
            'finalizado': index > 1,
        } for index, registro in enumerate(frequencias, start=1)]

        return render(request, self.template_name, {
            'comprovantes': comprovantes,
            'bolsista': bolsista,
            'supervisor_visualizando': tipo_usuario == 'supervisor',
        })

# RELATÓRIO DE FREQUÊNCIA
class RelatorioFrequenciaView(LoginNecessarioMixin, View):
    template_name = 'operacional/relatorio.html'
    
    def get(self, request, bolsista_id, ano=None, mes=None):
        bolsista = get_object_or_404(Bolsista, id=bolsista_id)
        hoje = timezone.localtime(timezone.now())

        try:
            ano = int(ano or request.GET.get('ano', hoje.year))
            mes = int(mes or request.GET.get('mes', hoje.month))
            if mes < 1 or mes > 12:
                raise ValueError
        except (ValueError, TypeError):
            ano, mes = hoje.year, hoje.month

        primeiro_dia = date(ano, mes, 1)
        ultimo_dia = date(ano, mes, calendar.monthrange(ano, mes)[1])

        registros = Frequencia.objects.filter(bolsista=bolsista, data__range=(primeiro_dia, ultimo_dia)).order_by('data')
        token = gerar_token_qr()

        return render(request, self.template_name, {
            'registros': registros,
            'bolsista': bolsista,
            'mes': mes,
            'ano': ano,
            'supervisor': None,
            'data_assinatura': hoje,
            'data_emissao': hoje,
            'codigo_verificador': str(bolsista.id).zfill(6),
            'codigo_autenticacao': token,
            'qr_code_url': f"data:image/png;base64,{gerar_imagem_qr(token)}" if token else None,
        })

# MINHAS TAREFAS
class MinhasTarefasView(LoginNecessarioMixin, ListView):
    model = TarefaBolsista
    template_name = 'operacional/minhas_tarefas.html'
    context_object_name = 'projetos'

    @cached_property
    def supervisor(self):
        if self.request.session.get('tipo_usuario') == 'supervisor':
            return get_object_or_404(Supervisor, pk=self.request.session.get('usuario_id'))
        return None

    def get_queryset(self):
        usuario_id = self.request.session.get('usuario_id')
        sup = self.supervisor

        atualizar_status_tarefas(None if sup else usuario_id)

        if sup:
            projetos = Projeto.objects.select_related('categoria')
            if not sup.is_supervisor_geral_projeto:
                projetos = projetos.filter(responsaveis=sup)
            projetos = projetos.annotate(
                quantidade_tarefas=Count(
                    'tarefas', filter=Q(tarefas__bolsa__isnull=True), distinct=True
                )
            ).order_by('nome')

            return [{
                'projeto__id': p.id,
                'projeto__nome': p.nome,
                'projeto__categoria__nome': p.categoria.nome,
                'projeto__status_do_projeto': p.status_do_projeto,
                'quantidade_tarefas': p.quantidade_tarefas,
            } for p in projetos]

        if usuario_id:
            return ParticipacaoProjeto.objects.filter(
                bolsista_id=usuario_id,
                ativo=True
            ).values(
                'projeto__id', 'projeto__nome',
                'projeto__categoria__nome', 'projeto__status_do_projeto'
            ).annotate(
                quantidade_tarefas=Count(
                    'projeto__tarefas',
                    filter=Q(
                        projeto__tarefas__bolsista_id=usuario_id,
                        projeto__tarefas__bolsa__isnull=True
                    ),
                    distinct=True
                )
            ).order_by('projeto__nome')

        return ParticipacaoProjeto.objects.none()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        usuario_id = self.request.session.get('usuario_id')
        sup = self.supervisor

        if sup:
            bolsas = Bolsa.objects.filter(ativo=True).prefetch_related('setores')
            if not sup.is_supervisor_geral_bolsa:
                bolsas = bolsas.filter(setores=sup.setor_id) if sup.setor_id else bolsas.none()
            bolsas = bolsas.annotate(
                quantidade_tarefas=Count(
                    'tarefas', filter=Q(tarefas__projeto__isnull=True), distinct=True
                )
            ).order_by('titulo')

            context['bolsas'] = [{
                'bolsa__id': b.id,
                'bolsa__titulo': b.titulo,
                'bolsa__ativo': b.ativo,
                'bolsista__setor__id': None,
                'bolsista__setor__nome': ', '.join(s.nome for s in b.setores.all()),
                'quantidade_tarefas': b.quantidade_tarefas,
            } for b in bolsas]

        elif usuario_id:
            context['bolsas'] = VinculoBolsistaBolsa.objects.filter(
                bolsista_id=usuario_id,
                ativo=True,
                bolsa__ativo=True
            ).values(
                'bolsa__id', 'bolsa__titulo', 'bolsa__ativo',
                'bolsista__setor__id', 'bolsista__setor__nome'
            ).annotate(
                quantidade_tarefas=Count(
                    'bolsa__tarefas',
                    filter=Q(
                        bolsa__tarefas__bolsista_id=usuario_id,
                        bolsa__tarefas__projeto__isnull=True
                    ),
                    distinct=True
                )
            ).order_by('bolsa__titulo')

        else:
            context['bolsas'] = VinculoBolsistaBolsa.objects.none()

        return context


class DetalhesMinhasTarefasView(LoginNecessarioMixin, ListView):
    model = TarefaBolsista
    template_name = 'operacional/detalhes_minhas_tarefas.html'
    context_object_name = 'tarefas'

    def get_queryset(self):
        usuario_id = self.request.session.get('usuario_id')
        tipo_usuario = self.request.session.get('tipo_usuario')
        tipo = self.request.GET.get('tipo')
        objeto_id = self.kwargs.get('objeto_id')

        if not usuario_id or not objeto_id:
            return TarefaBolsista.objects.none()

        tarefas = TarefaBolsista.objects.select_related(
            'projeto',
            'bolsa',
            'bolsista',
            'criado_por_bolsista'
        ).prefetch_related('supervisores')

        # BOLSISTA
        if tipo_usuario == 'bolsista':

            if tipo == 'projeto':
                return tarefas.filter(
                    bolsista_id=usuario_id,
                    projeto_id=objeto_id,
                    projeto__participacoes__bolsista_id=usuario_id,
                    projeto__participacoes__ativo=True,
                    bolsa__isnull=True
                ).order_by('-data_criacao')

            elif tipo == 'bolsa':
                return tarefas.filter(
                    bolsista_id=usuario_id,
                    bolsa_id=objeto_id,
                    projeto__isnull=True
                ).order_by('-data_criacao')

        # SUPERVISOR
        elif tipo_usuario == 'supervisor':
            supervisor = get_object_or_404(
                Supervisor,
                pk=usuario_id,
                ativo=True
            )

            acesso = Q(supervisores=supervisor)

            if tipo == 'projeto':
                if supervisor.is_supervisor_geral_projeto:
                    acesso |= Q(projeto_id=objeto_id)
                else:
                    acesso |= Q(
                        projeto_id=objeto_id,
                        projeto__responsaveis=supervisor
                    )

                return tarefas.filter(
                    projeto_id=objeto_id,
                    bolsa__isnull=True
                ).filter(acesso).distinct().order_by('-data_criacao')

            elif tipo == 'bolsa':
                if supervisor.is_supervisor_geral_bolsa:
                    acesso |= Q(bolsa_id=objeto_id)
                elif supervisor.setor_id:
                    acesso |= Q(
                        bolsa_id=objeto_id,
                        bolsa__setores=supervisor.setor_id,
                        bolsista__setor_id=supervisor.setor_id
                    )

                return tarefas.filter(
                    bolsa_id=objeto_id,
                    projeto__isnull=True
                ).filter(acesso).distinct().order_by('-data_criacao')

        return TarefaBolsista.objects.none()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        usuario_id = self.request.session.get('usuario_id')
        tipo_usuario = self.request.session.get('tipo_usuario')
        tipo = self.request.GET.get('tipo')
        objeto_id = self.kwargs.get('objeto_id')

        context['tipo'] = tipo
        context['is_supervisor'] = tipo_usuario == 'supervisor'
        context['pode_gerenciar'] = False

        if tipo_usuario == 'bolsista':

            if tipo == 'bolsa':
                vinculo = get_object_or_404(
                    VinculoBolsistaBolsa.objects.select_related('bolsa'),
                    bolsista_id=usuario_id,
                    bolsa_id=objeto_id,
                    ativo=True,
                    bolsa__ativo=True
                )
                context['objeto'] = vinculo.bolsa

            elif tipo == 'projeto':
                participacao = get_object_or_404(
                    ParticipacaoProjeto.objects.select_related('projeto'),
                    bolsista_id=usuario_id,
                    projeto_id=objeto_id,
                    ativo=True
                )
                context['objeto'] = participacao.projeto

        elif tipo_usuario == 'supervisor':

            if tipo == 'bolsa':
                context['objeto'] = get_object_or_404(
                    Bolsa,
                    pk=objeto_id,
                    ativo=True
                )

            elif tipo == 'projeto':
                context['objeto'] = get_object_or_404(
                    Projeto,
                    pk=objeto_id
                )

            supervisor = Supervisor.objects.filter(pk=usuario_id, ativo=True).first()
            context['pode_gerenciar'] = bool(
                supervisor
                and context.get('objeto')
                and supervisor_pode_gerenciar(supervisor, tipo, context['objeto'])
            )

        return context

    
#DETALHAR TAREFA DE PROJETO
class DetalharTarefaProjetoView(LoginNecessarioMixin, DetailView):
    model = TarefaBolsista
    template_name = 'operacional/detalhe_tarefa_projeto.html'
    context_object_name = 'tarefa'

    def get_queryset(self):
        tipo_usuario = self.request.session.get('tipo_usuario')
        usuario_id = self.request.session.get('usuario_id')

        tarefas = TarefaBolsista.objects.select_related(
            'bolsista',
            'bolsista__setor',
            'projeto',
            'projeto__categoria',
            'criado_por_bolsista',
        ).prefetch_related(
            'supervisores',
            'projeto__responsaveis',
        ).filter(
            projeto__isnull=False,
            bolsa__isnull=True
        )

        if tipo_usuario == 'bolsista':
            return tarefas.filter(
                bolsista_id=usuario_id
            )

        if tipo_usuario == 'supervisor':
            sup = get_object_or_404(
                Supervisor,
                pk=usuario_id
            )

            acesso = Q(supervisores=sup)

            if sup.is_supervisor_geral_projeto:
                acesso |= Q(projeto__isnull=False)

            else:
                acesso |= Q(projeto__responsaveis=sup)

            return tarefas.filter(acesso).distinct()

        return TarefaBolsista.objects.none()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context['is_supervisor'] = (
            self.request.session.get('tipo_usuario') == 'supervisor'
        )

        return context
    
#DETALHAR TAREFA DE BOLSA
class DetalharTarefaBolsaView(LoginNecessarioMixin, DetailView):
    model = TarefaBolsista
    template_name = 'operacional/detalhe_tarefa_bolsa.html'
    context_object_name = 'tarefa'

    def get_queryset(self):
        tipo_usuario = self.request.session.get('tipo_usuario')
        usuario_id = self.request.session.get('usuario_id')

        tarefas = TarefaBolsista.objects.select_related(
            'bolsista',
            'bolsista__setor',
            'bolsa',
            'criado_por_bolsista',
        ).prefetch_related(
            'supervisores',
            'bolsa__setores',
        ).filter(
            bolsa__isnull=False,
            projeto__isnull=True
        )

        if tipo_usuario == 'bolsista':
            return tarefas.filter(
                bolsista_id=usuario_id
            )

        if tipo_usuario == 'supervisor':
            sup = get_object_or_404(
                Supervisor,
                pk=usuario_id
            )

            acesso = Q(supervisores=sup)

            if sup.is_supervisor_geral_bolsa:
                acesso |= Q(bolsa__isnull=False)

            elif sup.setor_id:
                acesso |= Q(
                    bolsa__setores=sup.setor_id,
                    bolsista__setor_id=sup.setor_id
                )

            return tarefas.filter(acesso).distinct()

        return TarefaBolsista.objects.none()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context['is_supervisor'] = (
            self.request.session.get('tipo_usuario') == 'supervisor'
        )

        supervisores = Supervisor.objects.filter(
                setor__bolsas=self.object.bolsa
            ).distinct()

        context['supervisores'] = supervisores
        
        return context
    
    
    
# ADICIONAR TAREFAS
class AdicionarTarefasView(LoginNecessarioMixin, CreateView):
    model = TarefaBolsista
    form_class = NovaTarefaForm
    template_name = 'operacional/adicionar_tarefa.html'

    @cached_property
    def supervisor(self):
        if self.request.session.get('tipo_usuario') == 'supervisor':
            return Supervisor.objects.filter(
                pk=self.request.session.get('usuario_id'), ativo=True
            ).first()
        return None

    @cached_property
    def bolsista(self):
        """Bolsista logado (None quando quem acessa é supervisor)."""
        if self.supervisor:
            return None
        return get_object_or_404(Bolsista, matricula=self.request.user.username)

    def get_tipo(self):
        return (self.request.GET.get('tipo') or self.request.POST.get('tipo') or 'projeto')

    def get_objeto_id(self):
        return (self.request.GET.get('objeto_id') or self.request.POST.get('objeto_id'))

    @cached_property
    def objeto(self):
        """Projeto ou bolsa da tarefa. 404 se não existir ou o usuário não tiver acesso."""
        tipo, objeto_id = self.get_tipo(), self.get_objeto_id()
        if tipo not in ('projeto', 'bolsa') or not objeto_id:
            raise Http404

        if self.supervisor:
            modelo = Bolsa if tipo == 'bolsa' else Projeto
            objeto = get_object_or_404(modelo, pk=objeto_id)
            if not supervisor_pode_gerenciar(self.supervisor, tipo, objeto):
                raise Http404
            return objeto

        if tipo == 'bolsa':
            return get_object_or_404(
                VinculoBolsistaBolsa.objects.select_related('bolsa'),
                bolsista=self.bolsista, bolsa_id=objeto_id, ativo=True, bolsa__ativo=True,
            ).bolsa

        return get_object_or_404(
            ParticipacaoProjeto.objects.select_related('projeto'),
            bolsista=self.bolsista, projeto_id=objeto_id, ativo=True,
        ).projeto

    def bolsistas_elegiveis(self):
        """Bolsistas com vínculo ativo no projeto/bolsa (do setor, se supervisor comum de bolsa)."""
        if self.get_tipo() == 'bolsa':
            qs = Bolsista.objects.filter(vinculos__bolsa=self.objeto, vinculos__ativo=True)
            if not self.supervisor.is_supervisor_geral_bolsa:
                qs = qs.filter(setor_id=self.supervisor.setor_id)
        else:
            qs = Bolsista.objects.filter(
                participacoes_projetos__projeto=self.objeto,
                participacoes_projetos__ativo=True,
            )
        return qs.distinct().order_by('matricula')

    def get_form_class(self):
        return NovaTarefaSupervisorForm if self.supervisor else NovaTarefaForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        tipo = self.get_tipo()
        kwargs['bolsista'] = self.bolsista
        kwargs['tipo'] = tipo
        kwargs['projeto'] = self.objeto if tipo == 'projeto' else None
        if self.supervisor:
            kwargs['bolsistas'] = self.bolsistas_elegiveis()
        return kwargs

    def get_success_url(self):
        return url_detalhes_tarefas(self.get_tipo(), self.objeto.pk)

    def form_valid(self, form):
        tipo = self.get_tipo()

        if self.supervisor:
            form.instance.bolsista = form.cleaned_data['bolsista_destino']
            form.instance.criado_por_bolsista = None
        else:
            form.instance.bolsista = self.bolsista
            form.instance.criado_por_bolsista = self.bolsista

        if tipo == 'bolsa':
            form.instance.bolsa = self.objeto
            form.instance.projeto = None
        else:
            form.instance.projeto = self.objeto
            form.instance.bolsa = None

        data_limite = timezone.localtime(form.instance.data_limite)
        agora = timezone.localtime(timezone.now())
        form.instance.status = 'PENDENTE' if data_limite <= agora else 'EM_ANDAMENTO'

        response = super().form_valid(form)

        if self.supervisor:
            self.object.supervisores.add(self.supervisor)
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tipo = self.get_tipo()
        context['tipo'] = tipo
        context['objeto'] = self.objeto
        context['is_supervisor'] = bool(self.supervisor)

        if tipo == 'bolsa':
            context['setor'] = self.bolsista.setor if self.bolsista else self.supervisor.setor
        else:
            context['projeto'] = self.objeto
        return context
    
# EDITAR TAREFAS BOLSA
class EditarTarefaBolsaView(LoginNecessarioMixin, UpdateView):
    model = TarefaBolsista
    form_class = EditarTarefaBolsaForm
    template_name = 'operacional/adicionar_tarefa.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['tipo'] = 'bolsa'
        return context

    def get_success_url(self):
        return reverse(
            'operacional:detalhar_tarefa_bolsa',
            kwargs={'pk': self.object.pk}
        )

    def get_queryset(self):
        usuario_id = self.request.session.get('usuario_id')
        tipo_usuario = self.request.session.get('tipo_usuario')

        if tipo_usuario == 'bolsista':
            return TarefaBolsista.objects.filter(bolsista_id=usuario_id)

        elif tipo_usuario == 'supervisor':
            sup = get_object_or_404(Supervisor, pk=usuario_id)
            acesso = Q(supervisores=sup)

            if sup.is_supervisor_geral_projeto:
                acesso |= Q(projeto__isnull=False)

            if sup.is_supervisor_geral_bolsa:
                acesso |= Q(bolsa__isnull=False)

            elif sup.setor_id:
                acesso |= Q(
                    bolsa__setores=sup.setor_id,
                    bolsista__setor_id=sup.setor_id
                )

            return TarefaBolsista.objects.filter(acesso).distinct()

        return TarefaBolsista.objects.none()    

# EDITAR TAREFAS PROJETO
class EditarTarefaProjetoView(LoginNecessarioMixin, UpdateView):
    model = TarefaBolsista
    form_class = EditarTarefaProjetoForm
    template_name = 'operacional/adicionar_tarefa.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['tipo'] = 'projeto'
        return context
    
    def get_success_url(self):
        return reverse(
            'operacional:detalhar_tarefa_projeto',
            kwargs={'pk': self.object.pk}
        )

    def get_queryset(self):
        usuario_id = self.request.session.get('usuario_id')
        tipo_usuario = self.request.session.get('tipo_usuario')

        if tipo_usuario == 'bolsista':
            return TarefaBolsista.objects.filter(bolsista_id=usuario_id)

        elif tipo_usuario == 'supervisor':
            sup = get_object_or_404(Supervisor, pk=usuario_id)
            acesso = Q(supervisores=sup)

            if sup.is_supervisor_geral_projeto:
                acesso |= Q(projeto__isnull=False)

            if sup.is_supervisor_geral_bolsa:
                acesso |= Q(bolsa__isnull=False)

            elif sup.setor_id:
                acesso |= Q(
                    bolsa__setores=sup.setor_id,
                    bolsista__setor_id=sup.setor_id
                )

            return TarefaBolsista.objects.filter(acesso).distinct()

        return TarefaBolsista.objects.none()

# MINHA AGENDA        
class MinhaAgendaView(LoginNecessarioMixin, ListView):
    model = AgendaBolsista
    template_name = 'operacional/minha_agenda.html'
    context_object_name = 'agendas'

    def get_periodo(self):
        hoje = date.today()

        try:
            ano = int(self.request.GET.get('ano', hoje.year))
            mes = int(self.request.GET.get('mes', hoje.month))
            date(ano, mes, 1)

        except (TypeError, ValueError):
            ano, mes = hoje.year, hoje.month

        return ano, mes

    def get_queryset(self):
        usuario_id = self.request.session.get('usuario_id')

        if usuario_id:
            atualizar_status_tarefas(usuario_id)
    
        if not usuario_id:
            return AgendaBolsista.objects.none()

        ano, mes = self.get_periodo()

        return AgendaBolsista.objects.filter(
            bolsista_id=usuario_id,
            data__year=ano,
            data__month=mes
        ).order_by('data', 'hora')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        usuario_id = self.request.session.get('usuario_id')
        ano, mes = self.get_periodo()
        hoje = date.today()

        tarefas_por_dia = defaultdict(list)

        for agenda in context['agendas']:
            tarefas_por_dia[agenda.data].append({
                'titulo': agenda.titulo,
                'descricao': agenda.descricao,
                'hora': agenda.hora,
                'status': agenda.status,
                'origem': 'agenda',
            })

        if usuario_id:
            tarefas = TarefaBolsista.objects.filter(
                bolsista_id=usuario_id,
                data_limite__year=ano,
                data_limite__month=mes
            ).exclude(
                data_limite__isnull=True
            )

            for tarefa in tarefas:
                data_limite = timezone.localtime(tarefa.data_limite)

                data_tarefa = data_limite.date()

                status = {
                    'PENDENTE': 'pendente',
                    'EM_ANDAMENTO': 'em_andamento',
                    'CONCLUIDA': 'concluida',
                    'CANCELADA': 'cancelada',
                }.get(tarefa.status, 'pendente')
                
                if tarefa.bolsa:
                    origem_nome = tarefa.bolsa.titulo
                    bolsista = Bolsista.objects.get(pk=tarefa.bolsista_id)
                    setor_nome = bolsista.setor.nome if bolsista.setor else ''
                else:
                    origem_nome = f'Projeto:{tarefa.projeto.nome}'
                    setor_nome = ''

                tarefas_por_dia[data_tarefa].append({
                    'titulo': tarefa.titulo,
                    'descricao': tarefa.descricao,
                    'hora': data_limite.time(),
                    'status': status,
                    'origem': 'tarefa',
                    'origem_nome': origem_nome,
                    'setor_nome': setor_nome,
                })

        for itens in tarefas_por_dia.values():
            itens.sort(
                key=lambda item: (
                    item['hora'] is None,
                    item['hora'] or time.min
                )
            )

        dias = []

        for d in calendar.Calendar(firstweekday=6).itermonthdates(ano, mes):
            no_mes = d.month == mes

            dias.append({'data': d, 'no_mes': no_mes, 'fim_de_semana': d.weekday() >= 5, 'hoje': d == hoje,  'tarefas': tarefas_por_dia.get(d, []) if no_mes else [],})

        context.update({'dias': dias, 'mes_nome': MESES[mes], 'ano': ano})

        return context

class SupervisorGeralBolsaNecessarioMixin:
    """Só o supervisor geral de bolsa gerencia setores."""
    def dispatch(self, request, *args, **kwargs):
        if (
            not request.user.is_authenticated
            or request.session.get('tipo_usuario') != 'supervisor'
            or not request.session.get('usuario_id')
        ):
            return redirect('users:login')

        supervisor = Supervisor.objects.filter(
            pk=request.session.get('usuario_id')
        ).first()
        if not supervisor or not supervisor.is_supervisor_geral_bolsa:
            messages.error(request, 'Apenas o supervisor geral de bolsa pode gerenciar setores.')
            return redirect('operacional:index')

        return super().dispatch(request, *args, **kwargs)

class GerenciarSetoresView(SupervisorGeralBolsaNecessarioMixin, ListView):
    model = Setor
    template_name = 'operacional/gerenciar_setores.html'
    context_object_name = 'setores'

    def get_queryset(self):
        return Setor.objects.annotate(
            total_supervisores=Count('supervisores', distinct=True),
            total_bolsistas=Count('bolsistas', distinct=True),
        ).order_by('nome')


class CriarSetorView(SupervisorGeralBolsaNecessarioMixin, CreateView):
    model = Setor
    form_class = SetorForm
    template_name = 'operacional/criar_setor.html'
    success_url = reverse_lazy('operacional:gerenciar_setores')

    def form_valid(self, form):
        messages.success(self.request, 'Setor cadastrado com sucesso.')
        return super().form_valid(form)


class DetalharSetorView(SupervisorGeralBolsaNecessarioMixin, DetailView):
    model = Setor
    template_name = 'operacional/detalhar_setor.html'
    context_object_name = 'setor'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        setor = self.object

        bolsistas = list(setor.bolsistas.order_by('matricula'))

        # Bolsista.nome é uma property que consulta o User; busco todos de uma vez
        User = get_user_model()
        nomes = dict(
            User.objects.filter(
                username__in=[str(b.matricula) for b in bolsistas]
            ).values_list('username', 'first_name')
        )
        for b in bolsistas:
            b.nome_exibicao = nomes.get(str(b.matricula)) or f'Bolsista {b.matricula}'

        context['supervisores'] = setor.supervisores.order_by('nome')
        context['bolsistas'] = bolsistas
        return context

class SupervisorGeralProjetoNecessarioMixin:
    """Só o supervisor geral de projeto gerencia projetos."""
    def dispatch(self, request, *args, **kwargs):
        if (
            not request.user.is_authenticated
            or request.session.get('tipo_usuario') != 'supervisor'
            or not request.session.get('usuario_id')
        ):
            return redirect('users:login')

        supervisor = Supervisor.objects.filter(
            pk=request.session.get('usuario_id')
        ).first()
        if not supervisor or not supervisor.is_supervisor_geral_projeto:
            messages.error(request, 'Apenas o supervisor geral de projeto pode gerenciar projetos.')
            return redirect('operacional:index')

        return super().dispatch(request, *args, **kwargs)


# GERENCIAR PROJETOS
class GerenciarProjetosView(SupervisorGeralProjetoNecessarioMixin, ListView):
    model = Projeto
    template_name = 'operacional/gerenciar_projetos.html'
    context_object_name = 'projetos'

    def get_queryset(self):
        return Projeto.objects.select_related('categoria').annotate(
            total_responsaveis=Count('supervisores_comuns', distinct=True),
            total_bolsistas=Count(
                'participacoes',
                filter=Q(participacoes__ativo=True),
                distinct=True,
            ),
        ).order_by('nome')


class CriarProjetoView(SupervisorGeralProjetoNecessarioMixin, CreateView):
    model = Projeto
    form_class = ProjetoForm
    template_name = 'operacional/criar_projeto.html'
    success_url = reverse_lazy('operacional:gerenciar_projetos')

    def form_valid(self, form):
        messages.success(self.request, 'Projeto cadastrado com sucesso.')
        return super().form_valid(form)


class DetalharProjetoView(SupervisorGeralProjetoNecessarioMixin, DetailView):
    model = Projeto
    template_name = 'operacional/detalhar_projeto.html'
    context_object_name = 'projeto'

    def get_queryset(self):
        return Projeto.objects.select_related('categoria')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        projeto = self.object

        participacoes = list(
            projeto.participacoes.select_related('bolsista').order_by('bolsista__matricula')
        )

        # Bolsista.nome é uma property que consulta o User; busco todos de uma vez
        User = get_user_model()
        nomes = dict(
            User.objects.filter(
                username__in=[str(p.bolsista.matricula) for p in participacoes]
            ).values_list('username', 'first_name')
        )
        for p in participacoes:
            p.nome_exibicao = nomes.get(str(p.bolsista.matricula)) or f'Bolsista {p.bolsista.matricula}'

        context['responsaveis'] = projeto.responsaveis.order_by('nome')
        context['participacoes'] = participacoes
        return context

class EditarProjetoView(SupervisorGeralProjetoNecessarioMixin, UpdateView):
    model = Projeto
    form_class = ProjetoForm
    template_name = 'operacional/criar_projeto.html'   
    success_url = reverse_lazy('operacional:gerenciar_projetos')

    def form_valid(self, form):
        messages.success(self.request, 'Projeto atualizado com sucesso.')
        return super().form_valid(form)

class SupervisorLogadoMixin:
    """Exige supervisor logado. As subclasses restringem com `pode_acessar`."""
    mensagem_negado = 'Acesso restrito a supervisores.'

    def pode_acessar(self, supervisor):
        return True

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated or not request.session.get('usuario_id'):
            return redirect('users:login')

        self.supervisor = None
        if request.session.get('tipo_usuario') == 'supervisor':
            self.supervisor = Supervisor.objects.filter(
                pk=request.session['usuario_id'], ativo=True
            ).first()

        if not self.supervisor or not self.pode_acessar(self.supervisor):
            messages.error(request, self.mensagem_negado)
            return redirect('operacional:index')

        return super().dispatch(request, *args, **kwargs)


class SupervisorGeralMixin(SupervisorLogadoMixin):
    mensagem_negado = 'Apenas supervisores gerais podem acessar esta página.'

    def pode_acessar(self, supervisor):
        return supervisor.is_supervisor_geral_bolsa or supervisor.is_supervisor_geral_projeto


def modo_gerenciamento(supervisor):
    """'supervisores' (geral de bolsa) ou 'responsaveis' (geral de projeto).
    Igual ao login: se tiver as duas flags, vale geral de bolsa."""
    return 'supervisores' if supervisor.is_supervisor_geral_bolsa else 'responsaveis'


def nomes_por_matricula(matriculas):
    """{matrícula: nome do SUAP} só de quem já fez o primeiro login."""
    usuarios = get_user_model().objects.filter(username__in=[str(m) for m in matriculas])
    return {u.username: u.first_name for u in usuarios if u.first_name}


def bolsistas_do_supervisor(sup):
    """Bolsistas que o supervisor acompanha: do setor, das bolsas/projetos que gerencia."""
    filtro = Q(pk__in=[])
    if sup.setor_id:
        filtro |= Q(setor_id=sup.setor_id)
    if sup.is_supervisor_geral_bolsa:
        filtro |= Q(vinculos__ativo=True)
    if sup.is_supervisor_geral_projeto:
        filtro |= Q(participacoes_projetos__ativo=True)
    filtro |= Q(participacoes_projetos__projeto__responsaveis=sup, participacoes_projetos__ativo=True)
    return Bolsista.objects.filter(filtro).distinct().order_by('matricula')


class CriarBolsistaView(SupervisorLogadoMixin, FormView):
    form_class = NovoBolsistaForm
    template_name = 'operacional/criar_bolsista.html'
    success_url = reverse_lazy('operacional:meus_bolsistas')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['supervisor'] = self.supervisor
        return kwargs

    def form_valid(self, form):
        bolsista, criado = form.save()
        if criado:
            messages.success(
                self.request,
                f'Bolsista de matrícula {bolsista.matricula} cadastrado. Nome e demais dados '
                'serão preenchidos com as informações do SUAP no primeiro acesso.'
            )
        else:
            messages.success(self.request, f'Novo vínculo adicionado ao bolsista {bolsista.matricula}.')
        return super().form_valid(form)


class GerenciarSupervisoresView(SupervisorGeralMixin, TemplateView):
    template_name = 'operacional/gerenciar_supervisores.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        modo = modo_gerenciamento(self.supervisor)

        if modo == 'supervisores':
            registros = Supervisor.objects.filter(
                is_supervisor_geral_bolsa=False,
                is_supervisor_geral_projeto=False,
                setor__isnull=False,
            ).select_related('setor')
        else:
            registros = Supervisor.objects.filter(
                projetos_supervisionados__isnull=False
            ).distinct().prefetch_related('projetos_supervisionados__projeto')

        registros = list(registros)
        nomes = nomes_por_matricula(s.matricula for s in registros)

        itens = []
        for s in registros:
            nome_suap = nomes.get(str(s.matricula))
            itens.append({
                'nome': nome_suap or s.nome,
                'matricula': s.matricula,
                'setor': s.setor.nome if s.setor_id else '',
                'projetos': (
                    [v.projeto.nome for v in s.projetos_supervisionados.all()]
                    if modo == 'responsaveis' else []
                ),
                'ativo': s.ativo,
                'primeiro_acesso_pendente': nome_suap is None,
            })
        itens.sort(key=lambda i: i['nome'].lower())

        context.update({'modo': modo, 'itens': itens})
        return context


class CriarSupervisorView(SupervisorGeralMixin, FormView):
    form_class = NovoSupervisorForm
    template_name = 'operacional/criar_supervisor.html'
    success_url = reverse_lazy('operacional:gerenciar_supervisores')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['modo'] = modo_gerenciamento(self.supervisor)
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['modo'] = modo_gerenciamento(self.supervisor)
        return context

    def form_valid(self, form):
        supervisor, criado = form.save()
        rotulo = 'Supervisor' if form.modo == 'supervisores' else 'Responsável'
        if criado:
            messages.success(
                self.request,
                f'{rotulo} de matrícula {supervisor.matricula} cadastrado. Nome e e-mail '
                'serão preenchidos com os dados do SUAP no primeiro acesso.'
            )
        else:
            messages.success(
                self.request,
                f'Projeto vinculado ao responsável de matrícula {supervisor.matricula}.'
            )
        return super().form_valid(form)

class AdicionarBolsistaVinculoView(SupervisorLogadoMixin, FormView):
    template_name = 'operacional/adicionar_bolsista_vinculo.html'

    @cached_property
    def tipo(self):
        if self.kwargs['tipo'] not in ('projeto', 'bolsa'):
            raise Http404
        return self.kwargs['tipo']

    @cached_property
    def objeto(self):
        modelo = Projeto if self.tipo == 'projeto' else Bolsa
        objeto = get_object_or_404(modelo, pk=self.kwargs['objeto_id'])
        if not supervisor_pode_gerenciar(self.supervisor, self.tipo, objeto):
            raise Http404
        return objeto

    def get_form_class(self):
        return ParticipacaoProjetoForm if self.tipo == 'projeto' else VinculoBolsaForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['objeto'] = self.objeto
        kwargs['supervisor'] = self.supervisor
        return kwargs

    def get_success_url(self):
        return url_detalhes_tarefas(self.tipo, self.objeto.pk)

    def form_valid(self, form):
        form.save()
        messages.success(self.request, 'Bolsista adicionado com sucesso.')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['tipo_origem'] = self.tipo
        context['objeto'] = self.objeto
        context['url_voltar'] = url_detalhes_tarefas(self.tipo, self.objeto.pk)
        context['sem_bolsistas'] = not context['form'].fields['bolsista'].queryset.exists()
        return context
    
    





# AVISOS

class ListaAvisosView(LoginNecessarioMixin, ListView):
    model = Aviso
    template_name = 'operacional/lista_avisos.html'
    context_object_name = 'avisos'
    ordering = ['-data_criacao']

    def get_queryset(self):
        visualizados = AvisoVisualizacao.objects.filter(
            aviso=OuterRef('pk'),
            usuario=self.request.user
        )

        return Aviso.objects.annotate(
            lido=Exists(visualizados)
        ).order_by('-data_criacao')

class MarcarAvisoVistoView(LoginNecessarioMixin, View):

    def post(self, request, pk):
        aviso = get_object_or_404(Aviso, pk=pk)

        AvisoVisualizacao.objects.get_or_create(
            aviso=aviso,
            usuario=request.user
        )

        messages.success(request, 'Aviso marcado como visto!')

        return redirect('operacional:lista_avisos')
    MeusBolsistasView


