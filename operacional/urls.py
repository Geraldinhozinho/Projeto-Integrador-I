from django.urls import path
from . import views

app_name = "operacional"

urlpatterns = [
    path("", views.IndexView.as_view(), name="index"),
    path("calendario-academico/", views.CalendarioAcademicoView.as_view(), name="calendario_academico"),
    path("calendario-academico/novo/", views.CriarEventoAcademicoView.as_view(), name="criar_evento_academico"),
    
    path("bolsistas/", views.BolsistasListView.as_view(), name="bolsistas"),
    path("bolsas/", views.BolsasListView.as_view(), name="bolsas"),
    
    path("frequencia/", views.FrequenciaView.as_view(), name="frequencia"),
    path("frequencia/<int:bolsista_id>/", views.FrequenciaBolsistaEspecificoView.as_view(), name="frequencia_bolsista"),
    
    path("registrar-entrada/", views.RegistrarEntradaView.as_view(), name="registrar_entrada"),
    path("registrar-saida/", views.RegistrarSaidaView.as_view(), name="registrar_saida"),
    
    path("meus-bolsistas/", views.MeusBolsistasView.as_view(), name="meus_bolsistas"),
    
    path("justificativa/criar/", views.CriarJustificativaView.as_view(), name="criar_justificativa"),
    path("justificativa/criar/<int:frequencia_pk>/", views.CriarJustificativaView.as_view(), name="criar_justificativa_frequencia"),
    path("justificativa/ver/<int:frequencia_pk>/", views.VerJustificativaView.as_view(), name="ver_justificativa"),
    path("justificativas/bolsista/<int:bolsista_id>/", views.ListaJustificativasBolsistaView.as_view(), name="lista_justificativas_bolsista"),
    path("justificativas/supervisor/", views.ListaJustificativasSupervisorView.as_view(), name="lista_justificativas_supervisor"),
    path("justificativa/aprovar/<int:justificativa_pk>/", views.AprovarRejeitarJustificativaView.as_view(), name="aprovar_rejeitar_justificativa"),

    path("minhas-tarefas/", views.MinhasTarefasView.as_view(), name="minhas_tarefas"),
    path('tarefa/<int:pk>/', views.DetalharTarefaProjetoView.as_view(), name='detalhar_tarefa_projeto'),
    path('detalhar-tarefa-bolsa/<int:pk>/', views.DetalharTarefaBolsaView.as_view(), name='detalhar_tarefa_bolsa'),
    path("detalhes-minhas-tarefas/<int:objeto_id>/", views.DetalhesMinhasTarefasView.as_view(), name="detalhes_minhas_tarefas"),
    path("adicionar-minhas-tarefas/", views.AdicionarTarefasView.as_view(), name="adicionar-minhas_tarefas"),
    path("editar-tarefa/<int:pk>/", views.EditarTarefaBolsaView.as_view(), name="editar_tarefa"),
    path("editar-tarefa-projeto/<int:pk>/", views.EditarTarefaProjetoView.as_view(), name="editar_tarefa_projeto"),
    

    path("minha-agenda/", views.MinhaAgendaView.as_view(), name="minha_agenda"),
    
    path("monitor-qrcode/", views.MonitorQRCodeView.as_view(), name="monitor_qrcode"),
    path("registrar-ponto-qr/", views.RegistrarPontoQRView.as_view(), name="registrar_ponto_qr"),
    path("autenticar-ponto/", views.AutenticarPontoView.as_view(), name="autenticar_ponto"),
    
    path("comprovantes/", views.ComprovantesMensaisView.as_view(), name="comprovantes_mensais"),
    path("comprovantes/<int:bolsista_id>/", views.ComprovantesMensaisView.as_view(), name="comprovantes_mensais_bolsista"),
    path("relatorio/<int:bolsista_id>/", views.RelatorioFrequenciaView.as_view(), name="relatorio_frequencia"),
    path("relatorio/<int:bolsista_id>/<int:ano>/<int:mes>/", views.RelatorioFrequenciaView.as_view(), name="relatorio_frequencia_periodo"),
    path('relatorio/pdf/<int:bolsista_id>/<int:mes>/<int:ano>/', views.gerar_pdf_frequencia, name='gerar_pdf'),

    path('setores/', views.GerenciarSetoresView.as_view(), name='gerenciar_setores'),
    path('setores/novo/', views.CriarSetorView.as_view(), name='criar_setor'),
    path('setores/<int:pk>/', views.DetalharSetorView.as_view(), name='detalhar_setor'),

    path("vinculos/<str:tipo>/<int:objeto_id>/adicionar-bolsista/", views.AdicionarBolsistaVinculoView.as_view(), name="adicionar_bolsista_vinculo"),

    path('projetos/', views.GerenciarProjetosView.as_view(), name='gerenciar_projetos'),
    path('projetos/novo/', views.CriarProjetoView.as_view(), name='criar_projeto'),
    path('projetos/<int:pk>/', views.DetalharProjetoView.as_view(), name='detalhar_projeto'),
    path('projetos/<int:pk>/editar/', views.EditarProjetoView.as_view(), name='editar_projeto'),

    path('bolsistas/novo/', views.CriarBolsistaView.as_view(), name='criar_bolsista'),
    path('supervisores/', views.GerenciarSupervisoresView.as_view(), name='gerenciar_supervisores'),
    path('supervisores/novo/', views.CriarSupervisorView.as_view(), name='criar_supervisor'),

    # path('tarefa/<int:pk>/', views.DetalharTarefaView.as_view(), name='detalhar_tarefa'),
#     path(
#         'clockif/detalhes-minhas-tarefas/<int:objeto_id>/',
#         views.DetalhesMinhasTarefasView.as_view(),
#         name='detalhes_minhas_tarefas'
#     ),

#     path(
#         'clockif/tarefa/<int:pk>/',
#         views.DetalharTarefaView.as_view(),
#         name='detalhar_tarefa'
# ),
]