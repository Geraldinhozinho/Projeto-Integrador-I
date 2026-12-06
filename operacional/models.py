











from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone

class Setor(models.Model):
    """Setor da organização onde bolsistas e supervisores atuam"""
    nome = models.CharField(max_length=100)

    def __str__(self):
        return self.nome

class Bolsa(models.Model):
    """Bolsa disponível para bolsistas"""
    titulo = models.CharField(max_length=100, unique=True)
    remuneracao = models.DecimalField(max_digits=10, decimal_places=2)
    carga_horaria_semanal = models.IntegerField()
    data_inicio = models.DateField()
    data_fim = models.DateField(null=True, blank=True)
    ativo = models.BooleanField(default=True)
    setores = models.ManyToManyField(Setor, related_name='bolsas', blank=True)

    def clean(self):
        super().clean()
        if self.remuneracao is not None and self.remuneracao <= 0:
            raise ValidationError({'remuneracao': 'A remuneração deve ser maior que zero.'})
        if self.data_fim and self.data_inicio and self.data_fim < self.data_inicio:
            raise ValidationError({'data_fim': 'Data fim deve ser posterior à data início.'})
        if self.carga_horaria_semanal is not None and self.carga_horaria_semanal <= 0:
            raise ValidationError({'carga_horaria_semanal': 'A carga horária semanal deve ser maior que zero.'})

    def __str__(self):
        return self.titulo
    
class Supervisor(models.Model):
    """
    Supervisor que pode ser:
    - Geral de Bolsa: gerencia todos os setores e supervisores comuns
    - Geral de Projeto: cadastra projetos e responsáveis
    - Comum: vinculado a setor (bolsa) ou projeto específico
    """
    nome = models.CharField(max_length=100)
    matricula = models.IntegerField(unique=True)
    email = models.EmailField()
    ativo = models.BooleanField(default=True)
    
    # Flags para identificar tipo de supervisor
    is_supervisor_geral_bolsa = models.BooleanField(default=False, help_text="Supervisor geral que gerencia todos os setores e supervisores de bolsa")
    is_supervisor_geral_projeto = models.BooleanField(default=False, help_text="Supervisor geral que cadastra projetos e responsáveis")
    
    # Vínculo com setor (apenas para supervisor comum de bolsa)
    setor = models.ForeignKey(Setor, on_delete=models.PROTECT, related_name='supervisores', null=True, blank=True, help_text="Setor do supervisor comum de bolsa")

    def clean(self):
        super().clean()
        # Supervisor comum de bolsa deve ter setor
        if not self.is_supervisor_geral_bolsa and not self.is_supervisor_geral_projeto:
            if not self.setor:
                raise ValidationError({'setor': 'Supervisor comum deve ter um setor vinculado.'})
        
        # Supervisor geral não deve ter setor específico
        if self.is_supervisor_geral_bolsa or self.is_supervisor_geral_projeto:
            if self.setor:
                raise ValidationError({'setor': 'Supervisor geral não deve ter setor específico.'})

    def __str__(self):
        return self.nome
    
    def is_supervisor_comum_bolsa(self):
        """Verifica se é supervisor comum de bolsa"""
        return not self.is_supervisor_geral_bolsa and not self.is_supervisor_geral_projeto and self.setor
    
    def is_supervisor_comum_projeto(self):
        """Verifica se é supervisor comum de projeto"""
        return not self.is_supervisor_geral_bolsa and not self.is_supervisor_geral_projeto and not self.setor

class Bolsista(models.Model):
    """Bolsista que pode participar de bolsas e/ou projetos"""
    nome = models.CharField(max_length=100)
    matricula = models.IntegerField()
    email = models.EmailField()
    cpf = models.CharField(max_length=11)
    # Vínculo com setor (para bolsistas de bolsa)
    setor = models.ForeignKey(Setor, on_delete=models.CASCADE, related_name="bolsistas", null=True, blank=True)
    cadastrado_por = models.ForeignKey(Supervisor, on_delete=models.SET_NULL, related_name="bolsistas_cadastrados", null=True, blank=True)
    ativo = models.BooleanField(default=True)

    def __str__(self):
        return self.nome
    
    def tem_bolsa_ativa(self):
        """Verifica se o bolsista tem vínculo ativo com alguma bolsa"""
        return self.vinculos.filter(bolsa__ativo=True).exists()

class VinculoSupervisorProjeto(models.Model):
    """Víncula supervisor comum a um projeto específico"""
    supervisor = models.ForeignKey(Supervisor, on_delete=models.CASCADE, related_name='projetos_supervisionados')
    projeto = models.ForeignKey('Projeto', on_delete=models.CASCADE, related_name='supervisores_comuns')

    class Meta:
        unique_together = ['supervisor', 'projeto']

    def __str__(self):
        return f"{self.supervisor.nome} - {self.projeto.nome}"
      
class VinculoBolsistaBolsa(models.Model):
    """Vínculo entre bolsista e bolsa"""
    bolsista = models.ForeignKey(Bolsista, on_delete=models.CASCADE, related_name="vinculos")
    bolsa = models.ForeignKey(Bolsa, on_delete=models.CASCADE, related_name="vinculos")
    remuneracao = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    data_inicio = models.DateField()
    data_fim = models.DateField(null=True, blank=True)
    ativo = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.bolsista} - {self.bolsa}"  

class CategoriaProjeto(models.Model):
    """Categoria do projeto"""
    nome = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.nome   
    
class Projeto(models.Model):
    """Projeto de pesquisa/extensão"""
    categoria = models.ForeignKey(CategoriaProjeto, on_delete=models.PROTECT, related_name='projetos')
    descricao = models.TextField()
    numero_edital = models.CharField(max_length=50)
    nome = models.CharField(max_length=150)
    quantidade_bolsistas_remunerados = models.IntegerField()
    carga_horaria_semanal = models.IntegerField()
    data_inicio = models.DateField()
    data_fim = models.DateField()

    # Responsáveis pelo projeto (supervisores gerais ou comuns)
    responsaveis = models.ManyToManyField(
        Supervisor,
        related_name='projetos_responsaveis',
        through='VinculoSupervisorProjeto'
    )

    def __str__(self):
        return self.nome
    
class ParticipacaoProjeto(models.Model):
    """Participação de bolsista em projeto"""
    TIPO_CHOICES = [
        ('REMUNERADO', 'Remunerado'),
        ('VOLUNTARIO', 'Voluntário'),
    ]

    projeto = models.ForeignKey(Projeto, on_delete=models.PROTECT, related_name='participacoes')
    bolsista = models.ForeignKey(Bolsista, on_delete=models.PROTECT, related_name='participacoes_projetos')
    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES)
    remuneracao = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    data_inicio = models.DateField()
    data_fim = models.DateField(null=True, blank=True)
    ativo = models.BooleanField(default=True)

    def clean(self):
        super().clean()
        # Bolsista remunerado em projeto não pode ter bolsa ativa
        if self.tipo == 'REMUNERADO' and self.ativo:
            if self.bolsista.tem_bolsa_ativa():
                raise ValidationError({
                    'bolsista': 'Bolsista remunerado em projeto não pode ter vínculo ativo com bolsa.'
                })
            if self.tipo == 'VOLUNTARIO' and self.remuneracao:
                self.remuneracao = None  # Remove remuneração se for voluntário

    def __str__(self):
        return f'{self.bolsista} - {self.projeto}'   
    
class AgendaBolsista(models.Model):
    """Agenda de tarefas e lembretes do bolsista"""
    titulo = models.CharField(max_length=100)
    data = models.DateField()
    descricao = models.TextField()
    bolsista = models.ForeignKey(Bolsista, on_delete=models.CASCADE, related_name="agendas")

    def __str__(self):
        return f"{self.data} - {self.titulo} - {self.bolsista}"

class AgendaSupervisor(models.Model):
    """Agenda de tarefas e lembretes do supervisor"""
    titulo = models.CharField(max_length=100)
    data = models.DateField()
    descricao = models.TextField()
    supervisor = models.ForeignKey(Supervisor, on_delete=models.CASCADE, related_name="agendas")

    def __str__(self):
        return f"{self.data} - {self.titulo} - {self.supervisor}"

class Frequencia(models.Model):
    """Registro de frequência diária do bolsista"""
    STATUS_CHOICES = [
        ('PENDENTE', 'Pendente'),
        ('EM_ABERTO', 'Em Aberto'),
        ('CONCLUIDA', 'Concluída'),
        ('ASSINADA', 'Assinada')
    ]
    
    OBSERVACAO_CHOICES = [
        ('JUSTIFICADA', 'Justificada'),
        ('FIM_DE_SEMANA', 'Fim de Semana'),
        ('FERIADO', 'Feriado')
    ]

    data = models.DateField()
    hora_entrada = models.TimeField(null=True, blank=True)
    hora_saida = models.TimeField(null=True, blank=True)
    assinatura = models.BooleanField(default=False)
    observacao = models.CharField(max_length=50, choices=OBSERVACAO_CHOICES, null=True, blank=True)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='EM_ABERTO')
    documentos = models.FileField(upload_to='documentos_frequencia/', null=True, blank=True)
    bolsista = models.ForeignKey(Bolsista, on_delete=models.CASCADE, related_name='frequencias')
    token_qr = models.CharField(max_length=255, null=True, blank=True)
    
    class Meta:
        ordering = ['-data']
        unique_together = ['bolsista', 'data'] 

    def __str__(self):
        return f"{self.data} - {self.bolsista.nome}"

    def registrar_frequencia(self, bolsista, token=''):
        """Registra entrada ou saída do bolsista"""
        agora_local = timezone.localtime(timezone.now())
        hoje = agora_local.date()
        agora = agora_local.time()

        # Verifica se token já foi usado
        if token and Frequencia.objects.filter(token_qr=token).exists():
            return None, "Este QR Code já foi utilizado."

        freq_hoje = Frequencia.objects.filter(bolsista=bolsista, data=hoje).first()

        # Primeira entrada do dia
        if not freq_hoje:
            self.bolsista = bolsista
            self.data = hoje
            self.hora_entrada = agora
            self.status = 'EM_ABERTO'
            if token:  
                self.token_qr = token
            self.save()
            return self, "Entrada registrada com sucesso!"
        
        # Se está pendente, registra entrada
        elif freq_hoje.status == 'PENDENTE':
            freq_hoje.hora_entrada = agora
            freq_hoje.status = 'EM_ABERTO'
            if token: 
                freq_hoje.token_qr = token
            freq_hoje.save()
            return freq_hoje, "Entrada registrada com sucesso!"
        
        # Se está em aberto, registra saída
        elif freq_hoje.status == 'EM_ABERTO':
            freq_hoje.hora_saida = agora
            freq_hoje.status = 'CONCLUIDA'
            if token: 
                freq_hoje.token_qr = token
            freq_hoje.save()
            return freq_hoje, "Saída registrada com sucesso!"
        
        else:
            return freq_hoje, "Você já registrou entrada e saída hoje."
          
    def ajustar_frequencia(self, hora_saida, supervisor, justificativa):
        """
        Ajusta horário de saída (apenas supervisor comum com justificativa)
        """
        hora_saida_anterior = self.hora_saida

        self.hora_saida = hora_saida
        self.status = 'CONCLUIDA'
        self.save()

        # Registra no histórico
        Historico.objects.create(
            frequencia=self,
            usuario_responsavel=supervisor.nome,
            alteracao=f"Horário de saída ajustado de {hora_saida_anterior} para {hora_saida}. Motivo: {justificativa}"
        )

    def assinar_frequencia(self):
        """Assina frequência (supervisor comum no final do mês)"""
        self.assinatura = True
        self.status = 'ASSINADA'
        self.save()

    def pode_ser_assinada(self):
        """
        Verifica se frequência pode ser assinada (apenas no dia 1 do mês seguinte)
        """
        hoje = timezone.localdate()
        # Só pode assinar no dia 1 do mês seguinte ao da frequência
        proximo_mes_primeiro_dia = (self.data.replace(day=28) + timezone.timedelta(days=4)).replace(day=1)
        return hoje == proximo_mes_primeiro_dia and self.status == 'CONCLUIDA'

    def ver_frequencia(self):
        return f"Data: {self.data} | Entrada: {self.hora_entrada} | Saída: {self.hora_saida} | Status: {self.status}"

class Justificativa(models.Model):
    """Justificativa para ausência ou ajuste de frequência"""
    STATUS_CHOICES = [
        ('PENDENTE', 'Pendente'),
        ('APROVADA', 'Aprovada'),
        ('REJEITADA', 'Rejeitada'),
    ]

    data_inicio = models.DateField()
    data_final = models.DateField()
    motivo = models.TextField()
    informacao_complementar = models.TextField(blank=True)
    anexo = models.FileField(upload_to='justificativas/', null=True, blank=True)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='PENDENTE')
    descricao = models.TextField(blank=True)
    frequencia = models.ForeignKey(Frequencia, on_delete=models.CASCADE, related_name='justificativas', null=True, blank=True)
    bolsista = models.ForeignKey(Bolsista, on_delete=models.CASCADE, related_name='justificativas')

    def __str__(self):
        return f"{self.data_inicio} - {self.data_final} - {self.motivo}"

    def clean(self):
        super().clean()
        if self.data_final < self.data_inicio:
            raise ValidationError({'data_final': 'Data final deve ser posterior à data inicial.'})

    def cadastrar_justificativa(self):
        """Cadastra justificativa com status pendente"""
        self.status = 'PENDENTE'
        self.save()

    def validar_justificativa(self, aprovado):
        """Aprova ou rejeita justificativa"""
        self.status = 'APROVADA' if aprovado else 'REJEITADA'
        self.save()
        
        # Se aprovada e vinculada a frequência, atualiza observação
        if aprovado and self.frequencia:
            self.frequencia.observacao = 'JUSTIFICADA'
            self.frequencia.save()

class Historico(models.Model):
    """Histórico de alterações em frequências"""
    data_hora = models.DateTimeField(auto_now_add=True)
    alteracao = models.TextField()
    frequencia = models.ForeignKey(Frequencia, on_delete=models.CASCADE, related_name='historico')
    usuario_responsavel = models.CharField(max_length=100)

    class Meta:
        ordering = ['-data_hora']

    def __str__(self):
        return f"{self.data_hora} - {self.alteracao}"

    def ver_historico(self):
        return f"Data/Hora: {self.data_hora} | Alteração: {self.alteracao} | Responsável: {self.usuario_responsavel}"