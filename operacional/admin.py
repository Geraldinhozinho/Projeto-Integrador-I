
from django.contrib import admin
from .models import (
    Setor,
    Bolsa,
    Supervisor,
    Bolsista,
    VinculoSupervisorProjeto,
    VinculoBolsistaBolsa,
    CategoriaProjeto,
    Projeto,
    ParticipacaoProjeto,
    AgendaBolsista,
    AgendaSupervisor,
    Frequencia,
    Justificativa,
    Historico,
    CalendarioAcademico,
    TarefaBolsista,
)


@admin.register(Setor)
class SetorAdmin(admin.ModelAdmin):
    list_display = ('id', 'nome')
    search_fields = ('nome',)
    ordering = ('nome',)


@admin.register(Bolsa)
class BolsaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'titulo',
        'remuneracao',
        'carga_horaria_semanal',
        'data_inicio',
        'data_fim',
        'ativo',
    )
    list_filter = ('ativo', 'data_inicio', 'setores')
    search_fields = ('titulo', 'setores__nome')
    filter_horizontal = ('setores',)
    ordering = ('titulo',)


@admin.register(Supervisor)
class SupervisorAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'nome',
        'matricula',
        'email',
        'tipo_supervisor',
        'setor',
        'ativo',
    )
    list_filter = (
        'ativo',
        'is_supervisor_geral_bolsa',
        'is_supervisor_geral_projeto',
        'setor',
    )
    search_fields = (
        'nome',
        'matricula',
        'email',
        'setor__nome',
    )
    list_select_related = ('setor',)
    ordering = ('nome',)

    @admin.display(description='Tipo de supervisor')
    def tipo_supervisor(self, obj):
        if obj.is_supervisor_geral_bolsa:
            return 'Supervisor Geral de Bolsa'
        if obj.is_supervisor_geral_projeto:
            return 'Supervisor Geral de Projeto'
        if obj.setor:
            return 'Supervisor Comum de Bolsa'
        return 'Supervisor Comum de Projeto'


@admin.register(Bolsista)
class BolsistaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'matricula',
        'setor',
        'ativo',
        'tem_bolsa_ativa',
        'cadastrado_por',
    )
    list_filter = ('ativo', 'setor')
    search_fields = (
        'matricula',
        'email',
        'cpf',
    )
    list_select_related = ('setor',)


@admin.register(VinculoSupervisorProjeto)
class VinculoSupervisorProjetoAdmin(admin.ModelAdmin):
    list_display = ('id', 'supervisor', 'projeto')
    list_filter = ('projeto',)
    search_fields = (
        'supervisor__nome',
        'projeto__nome',
    )
    list_select_related = ('supervisor', 'projeto')


@admin.register(VinculoBolsistaBolsa)
class VinculoBolsistaBolsaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'bolsista',
        'bolsa',
        'remuneracao',
        'data_inicio',
        'data_fim',
        'ativo',
    )
    list_filter = ('ativo', 'bolsa', 'data_inicio')
    search_fields = (
        'bolsista__nome',
        'bolsista__matricula',
        'bolsa__titulo',
    )
    list_select_related = ('bolsista', 'bolsa')
    ordering = ('-data_inicio',)


@admin.register(CategoriaProjeto)
class CategoriaProjetoAdmin(admin.ModelAdmin):
    list_display = ('id', 'nome')
    search_fields = ('nome',)
    ordering = ('nome',)


class VinculoSupervisorProjetoInline(admin.TabularInline):
    model = VinculoSupervisorProjeto
    extra = 1
    autocomplete_fields = ('supervisor',)


class ParticipacaoProjetoInline(admin.TabularInline):
    model = ParticipacaoProjeto
    extra = 1
    autocomplete_fields = ('bolsista',)


@admin.register(Projeto)
class ProjetoAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'nome',
        'categoria',
        'numero_edital',
        'quantidade_bolsistas_remunerados',
        'carga_horaria_semanal',
        'data_inicio',
        'data_fim',
        'status_do_projeto',
    )
    list_filter = ('categoria', 'data_inicio', 'data_fim')
    search_fields = (
        'nome',
        'numero_edital',
        'categoria__nome',
    )
    list_select_related = ('categoria',)
    inlines = (
        VinculoSupervisorProjetoInline,
        ParticipacaoProjetoInline,
    )
    ordering = ('nome',)


@admin.register(ParticipacaoProjeto)
class ParticipacaoProjetoAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'projeto',
        'bolsista',
        'tipo',
        'remuneracao',
        'data_inicio',
        'data_fim',
        'ativo',
    )
    list_filter = ('tipo', 'ativo', 'projeto')
    search_fields = (
        'projeto__nome',
        'bolsista__nome',
        'bolsista__matricula',
    )
    list_select_related = ('projeto', 'bolsista')
    ordering = ('-data_inicio',)

@admin.register(TarefaBolsista)
class TarefaBolsistaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'titulo',
        'descricao',
        'data_criacao',
        'data_limite',
        'bolsista',
        'status',
    )
    list_filter = ('status', 'data_criacao', 'data_limite')
    search_fields = (
        'titulo',
        'descricao',
        'bolsista__nome',
    )
    list_select_related = ('bolsista',)
    ordering = ('-data_criacao',)    

@admin.register(AgendaBolsista)
class AgendaBolsistaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'titulo',
        'data',
        'descricao',
        'bolsista',
    )
    list_filter = ('data', 'bolsista')
    search_fields = (
        'titulo',
        'descricao',
        'bolsista__nome',
    )
    list_select_related = ('bolsista',)
    ordering = ('data',)


@admin.register(AgendaSupervisor)
class AgendaSupervisorAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'titulo',
        'data',
        'descricao',
        'supervisor',
    )
    list_filter = ('data', 'supervisor')
    search_fields = (
        'titulo',
        'descricao',
        'supervisor__nome',
    )
    list_select_related = ('supervisor',)
    ordering = ('data',)


class HistoricoInline(admin.TabularInline):
    model = Historico
    extra = 0
    can_delete = False
    readonly_fields = (
        'data_hora',
        'alteracao',
        'usuario_responsavel',
    )


class JustificativaInline(admin.TabularInline):
    model = Justificativa
    extra = 0
    fields = (
        'data_inicio',
        'data_final',
        'motivo',
        'status',
    )


@admin.register(Frequencia)
class FrequenciaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'bolsista',
        'data',
        'hora_entrada',
        'hora_saida',
        'status',
        'assinatura',
        'observacao',
    )
    list_filter = (
        'status',
        'assinatura',
        'observacao',
        'data',
    )
    search_fields = (
        'bolsista__nome',
        'bolsista__matricula',
        'token_qr',
    )
    list_select_related = ('bolsista',)
    readonly_fields = ('token_qr',)
    inlines = (
        HistoricoInline,
        JustificativaInline,
    )
    ordering = ('-data',)


@admin.register(Justificativa)
class JustificativaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'bolsista',
        'data_inicio',
        'data_final',
        'motivo_resumido',
        'status',
        'frequencia',
    )
    list_filter = ('status', 'data_inicio', 'data_final')
    search_fields = (
        'bolsista__nome',
        'bolsista__matricula',
        'motivo',
        'informacao_complementar',
    )
    list_select_related = ('bolsista', 'frequencia')
    ordering = ('-data_inicio',)

    @admin.display(description='Motivo')
    def motivo_resumido(self, obj):
        return obj.motivo[:50]


@admin.register(Historico)
class HistoricoAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'frequencia',
        'usuario_responsavel',
        'data_hora',
        'alteracao_resumida',
    )
    list_filter = ('data_hora',)
    search_fields = (
        'frequencia__bolsista__nome',
        'usuario_responsavel',
        'alteracao',
    )
    list_select_related = ('frequencia', 'frequencia__bolsista')
    readonly_fields = (
        'data_hora',
        'frequencia',
        'usuario_responsavel',
        'alteracao',
    )
    ordering = ('-data_hora',)

    @admin.display(description='Alteração')
    def alteracao_resumida(self, obj):
        return obj.alteracao[:70]

@admin.register(CalendarioAcademico)
class CalendarioAcademicoAdmin(admin.ModelAdmin):
    list_display = ('descricao', 'tipo', 'data_inicio', 'data_fim')
    list_filter = ('tipo',)
    date_hierarchy = 'data_inicio'