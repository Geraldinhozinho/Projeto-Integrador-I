from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.contrib.auth import get_user_model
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
    nome = models.CharField(max_length=100, default="Bolsista")
    """Bolsista que pode participar de bolsas e/ou projetos"""
    matricula = models.IntegerField()
    # Vínculo com setor (para bolsistas de bolsa)
    setor = models.ForeignKey(Setor, on_delete=models.CASCADE, related_name="bolsistas", null=True, blank=True)
    cadastrado_por = models.ForeignKey(Supervisor, on_delete=models.SET_NULL, related_name="bolsistas_cadastrados", null=True, blank=True)
    ativo = models.BooleanField(default=True)

    @property
    def nome(self):
        """Busca o nome do bolsista no usuário do Django vinculado à matrícula"""
        User = get_user_model()  
        try:
            user = User.objects.get(username=str(self.matricula))
            return user.first_name or f"Bolsista {self.matricula}"
        except User.DoesNotExist:
            return f"Bolsista {self.matricula}"
        
    def __str__(self):
        return f"{self.matricula} - {self.setor.nome if self.setor else 'Sem setor'}"
    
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
    choices=[
        ('EM_ANDAMENTO', 'Em andamento'),
        ('CONCLUIDO', 'Concluído'), 
        ('CANCELADO', 'Cancelado')
    ]
    
    categoria = models.ForeignKey(CategoriaProjeto, on_delete=models.PROTECT, related_name='projetos')
    descricao = models.TextField()
    numero_edital = models.CharField(max_length=50)
    nome = models.CharField(max_length=150)
    quantidade_bolsistas_remunerados = models.IntegerField()
    carga_horaria_semanal = models.IntegerField()
    data_inicio = models.DateField()
    data_fim = models.DateField()
    status_do_projeto = models.CharField(max_length=50, default='EM_ANDAMENTO', choices=choices)

    # Responsáveis pelo projeto (supervisores gerais ou comuns)
    responsaveis = models.ManyToManyField( Supervisor, related_name='projetos_responsaveis', through='VinculoSupervisorProjeto')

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

    class Status(models.TextChoices):
        PENDENTE = 'pendente', 'Pendente'
        CONCLUIDA = 'concluida', 'Concluída'
        CANCELADA = 'cancelada', 'Cancelada'

    titulo = models.CharField(max_length=100)
    data = models.DateField()
    hora = models.TimeField(null=True, blank=True)
    descricao = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDENTE)
    bolsista = models.ForeignKey(Bolsista, on_delete=models.CASCADE, related_name="agendas")

    class Meta:
        ordering = ['data', 'hora']

    def __str__(self):
        return f"{self.data} - {self.titulo} - {self.bolsista}"

class AgendaSupervisor(models.Model):
    """Agenda de tarefas e lembretes do supervisor"""

    class Status(models.TextChoices):
        PENDENTE = 'pendente', 'Pendente'
        CONCLUIDA = 'concluida', 'Concluída'
        CANCELADA = 'cancelada', 'Cancelada'

    titulo = models.CharField(max_length=100)
    data = models.DateField()
    hora = models.TimeField(null=True, blank=True)
    descricao = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDENTE)
    supervisor = models.ForeignKey(Supervisor, on_delete=models.CASCADE, related_name="agendas")

    class Meta:
        ordering = ['data', 'hora']

    def __str__(self):
        return f"{self.data} - {self.titulo} - {self.supervisor}"

class Frequencia(models.Model):
    """Registro de frequência diária do bolsista"""
    STATUS_CHOICES = [
        ('PENDENTE', 'Pendente'),
        ('EM_ABERTO', 'Em Aberto'),
        ('CONCLUIDA', 'Concluída'),
        ('ASSINADA', 'Assinada'),
        ('FALTA', 'Falta'),
        ('JUSTIFICADA', 'Justificada'),
        ('FIM_DE_SEMANA', 'Fim de Semana'),
    ]

    OBSERVACAO_CHOICES = [
        ('JUSTIFICADA', 'Justificada'),
        ('FIM_DE_SEMANA', 'Fim de Semana'),
        ('FERIADO', 'Feriado'),
        ('RECESSO', 'Recesso'),
        ('PROVAS_FINAIS', 'Provas Finais'),
        ('SEM_AULA', 'Sem Aula'),
        ('CAPACITACAO', 'Capacitação'),
    ]

    data = models.DateField()
    hora_entrada = models.TimeField(null=True, blank=True)
    hora_saida = models.TimeField(null=True, blank=True)
    assinatura = models.BooleanField(default=False)
    observacao = models.CharField(max_length=50, choices=OBSERVACAO_CHOICES, null=True, blank=True)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='EM_ABERTO')
    documentos = models.FileField(upload_to='documentos_frequencia/', null=True, blank=True)
    
    # Vínculo com bolsista
    bolsista = models.ForeignKey(Bolsista, on_delete=models.CASCADE, 
        related_name='frequencias')
    
    # Vínculo com bolsa OU projeto (um deles obrigatório)
    bolsa = models.ForeignKey(Bolsa, on_delete=models.CASCADE, 
        related_name='frequencias', null=True, blank=True)
    projeto = models.ForeignKey(Projeto, on_delete=models.CASCADE, 
        related_name='frequencias', null=True, blank=True)
    
    token_qr = models.CharField(max_length=255, null=True, blank=True)
    
    class Meta:
        ordering = ['-data']
        # Um bolsista pode ter frequência de bolsa E de projeto no mesmo dia
        unique_together = ['bolsista', 'data', 'bolsa', 'projeto'] 

    def __str__(self):
        origem = self.bolsa.titulo if self.bolsa else self.projeto
        return f"{self.data} - {self.bolsista.matricula} - {origem}"

    def clean(self):
        super().clean()
        # Deve ter exatamente um vínculo (bolsa OU projeto)
        if not self.bolsa and not self.projeto:
            raise ValidationError('A frequência deve estar vinculada a uma bolsa ou projeto.')
        if self.bolsa and self.projeto:
            raise ValidationError('A frequência não pode estar vinculada a ambos (bolsa e projeto).')
        
        # Verifica se o bolsista tem vínculo ativo com a bolsa/projeto
        if self.bolsa:
            if not VinculoBolsistaBolsa.objects.filter(
                bolsista=self.bolsista, bolsa=self.bolsa, ativo=True
            ).exists():
                raise ValidationError('Bolsista não tem vínculo ativo com esta bolsa.')
        
        if self.projeto:
            if not ParticipacaoProjeto.objects.filter(
                bolsista=self.bolsista, projeto=self.projeto, ativo=True
            ).exists():
                raise ValidationError('Bolsista não tem participação ativa neste projeto.')

    def registrar_frequencia(self, bolsista, origem, token=''):
        """
        Registra entrada ou saída do bolsista
        origem: instância de Bolsa ou Projeto
        """
        agora_local = timezone.localtime(timezone.now())
        hoje = agora_local.date()
        agora = agora_local.time()

        # Verifica se token já foi usado
        if token and Frequencia.objects.filter(token_qr=token).exists():
            return None, "Este QR Code já foi utilizado."

        # Determina se é bolsa ou projeto
        bolsa = origem if isinstance(origem, Bolsa) else None
        projeto = origem if isinstance(origem, Projeto) else None

        # Busca frequência do dia para este vínculo específico
        freq_hoje = Frequencia.objects.filter(bolsista=bolsista, data=hoje, bolsa=bolsa, projeto=projeto).first()

        # Primeira entrada do dia para este vínculo
        if not freq_hoje:
            self.bolsista = bolsista
            self.data = hoje
            self.bolsa = bolsa
            self.projeto = projeto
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
            return freq_hoje, "Você já registrou entrada e saída hoje para este vínculo."
          
    def ajustar_frequencia(self, hora_saida, supervisor, justificativa):
        """Ajusta horário de saída (apenas supervisor comum com justificativa)"""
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
        """Verifica se frequência pode ser assinada (apenas no dia 1 do mês seguinte)"""
        hoje = timezone.localdate()
        # Só pode assinar no dia 1 do mês seguinte ao da frequência
        if self.data.month == 12:
            proximo_mes_primeiro_dia = self.data.replace(year=self.data.year + 1, month=1, day=1)
        else:
            proximo_mes_primeiro_dia = self.data.replace(month=self.data.month + 1, day=1)
        return hoje == proximo_mes_primeiro_dia and self.status == 'CONCLUIDA'

    def ver_frequencia(self):
        origem = self.bolsa.titulo if self.bolsa else self.projeto.nome
        return f"Data: {self.data} | Origem: {origem} | Entrada: {self.hora_entrada} | Saída: {self.hora_saida} | Status: {self.status}"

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
    
class TarefaBolsista(models.Model):
    """
    Tarefa atribuída a um bolsista.
    Pode ser criada por:
    - Supervisor comum de bolsa: apenas para bolsistas do seu setor
    - Supervisor geral de bolsa: para qualquer bolsista
    - Supervisor geral de projeto: para bolsistas do projeto
    - Responsável do projeto (supervisor comum de projeto): para bolsistas do projeto
    """
    PRIORIDADE_CHOICES = [
        ('BAIXA', 'Baixa'),
        ('MEDIA', 'Média'),
        ('ALTA', 'Alta'),
    ]
    
    STATUS_CHOICES = [
        ('PENDENTE', 'Pendente'),
        ('EM_ANDAMENTO', 'Em andamento'),
        ('CONCLUIDA', 'Concluída'),
        ('CANCELADA', 'Cancelada')
    ]
    
    titulo = models.CharField(max_length=150)
    descricao = models.TextField()
    data_criacao = models.DateTimeField(auto_now_add=True)
    data_limite = models.DateTimeField(null=True, blank=True)
    prioridade = models.CharField(max_length=10, choices=PRIORIDADE_CHOICES, default='MEDIA')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='EM_ANDAMENTO')
    anexo = models.FileField(upload_to='tarefas_bolsista/', null=True, blank=True)
    criado_por_bolsista = models.ForeignKey(Bolsista, on_delete=models.CASCADE, null=True, blank=True,related_name='tarefas_criadas')  
    
    # Quem criou a tarefa
    supervisores = models.ManyToManyField(Supervisor, related_name='tarefas_criadas_bolsista', blank=True)
    
    # Para quem é a tarefa
    bolsista = models.ForeignKey(Bolsista, on_delete=models.CASCADE, 
        related_name='tarefas')
    
    # Projeto vinculado (obrigatório se o supervisor for de projeto)
    projeto = models.ForeignKey('Projeto', on_delete=models.CASCADE, 
        null=True, blank=True, related_name='tarefas')

    bolsa = models.ForeignKey('Bolsa', on_delete=models.CASCADE, null=True, blank=True, related_name='tarefas')

    def __str__(self):
        return f"{self.titulo} - {self.bolsista.nome} ({self.status})"

    def clean(self):
        super().clean()
        if self.data_limite and self.data_criacao and self.data_limite < self.data_criacao:
            raise ValidationError({'data_limite': 'Data limite não pode ser anterior à data de criação.'})

    def pode_criar(self):
        """
        Valida se o supervisor tem permissão para criar esta tarefa para o bolsista.
        Retorna (True, '') ou (False, 'mensagem de erro').
        """
        sup = self.supervisor
        bolsista_alvo = self.bolsista
        
        # 1. Supervisor geral de bolsa: pode para qualquer bolsista
        if sup.is_supervisor_geral_bolsa:
            return True, ''
        
        # 2. Supervisor comum de bolsa: só pode para bolsistas do seu setor
        if sup.is_supervisor_comum_bolsa():
            if bolsista_alvo.setor != sup.setor:
                return False, 'Supervisor comum só pode atribuir tarefas para bolsistas do seu setor.'
            return True, ''
        
        # 3. Supervisor geral de projeto: só para bolsistas do projeto vinculado
        if sup.is_supervisor_geral_projeto:
            if not self.projeto:
                return False, 'Supervisor geral de projeto deve vincular a tarefa a um projeto.'
            if not ParticipacaoProjeto.objects.filter(
                bolsista=bolsista_alvo, projeto=self.projeto, ativo=True
            ).exists():
                return False, 'Bolsista não participa deste projeto.'
            return True, ''
        
        # 4. Supervisor comum de projeto (responsável): só para bolsistas do projeto vinculado
        if sup.is_supervisor_comum_projeto():
            if not self.projeto:
                return False, 'Responsável do projeto deve vincular a tarefa a um projeto.'
            # Verifica se é responsável do projeto
            if not VinculoSupervisorProjeto.objects.filter(
                supervisor=sup, projeto=self.projeto
            ).exists():
                return False, 'Supervisor não é responsável deste projeto.'
            # Verifica se bolsista participa do projeto
            if not ParticipacaoProjeto.objects.filter(
                bolsista=bolsista_alvo, projeto=self.projeto, ativo=True
            ).exists():
                return False, 'Bolsista não participa deste projeto.'
            return True, ''
        
        return False, 'Supervisor sem permissão para criar tarefas.'

class TarefaSupervisor(models.Model):
    """
    Tarefa atribuída a um supervisor.
    Pode ser criada por:
    - Supervisor geral de bolsa: para qualquer supervisor (comum ou geral)
    - Supervisor geral de projeto: apenas para responsáveis do projeto
    """
    PRIORIDADE_CHOICES = [
        ('BAIXA', 'Baixa'),
        ('MEDIA', 'Média'),
        ('ALTA', 'Alta'),
    ]
    
    STATUS_CHOICES = [
        ('PENDENTE', 'Pendente'),
        ('EM_ANDAMENTO', 'Em andamento'),
        ('CONCLUIDA', 'Concluída'),
    ]
    
    titulo = models.CharField(max_length=150)
    descricao = models.TextField()
    data_criacao = models.DateTimeField(auto_now_add=True)
    data_limite = models.DateTimeField(null=True, blank=True)
    prioridade = models.CharField(max_length=10, choices=PRIORIDADE_CHOICES, default='MEDIA')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDENTE')
    
    # Quem criou a tarefa (supervisor geral)
    supervisor_geral = models.ForeignKey(Supervisor, on_delete=models.CASCADE, related_name='tarefas_criadas_supervisor')
    
    # Para quem é a tarefa (supervisor destinatário)
    supervisor_destinatario = models.ForeignKey(Supervisor, on_delete=models.CASCADE, related_name='tarefas_recebidas')
    
    # Projeto vinculado (obrigatório se o criador for supervisor geral de projeto)
    projeto = models.ForeignKey('Projeto', on_delete=models.CASCADE, null=True, blank=True, related_name='tarefas_supervisor')

    def __str__(self):
        return f"{self.titulo} - {self.supervisor_destinatario.nome} ({self.status})"

    def clean(self):
        super().clean()
        if self.data_limite and self.data_criacao and self.data_limite < self.data_criacao:
            raise ValidationError({'data_limite': 'Data limite não pode ser anterior à data de criação.'})

    def pode_criar(self):
        """
        Valida se o supervisor geral tem permissão para criar esta tarefa.
        Retorna (True, '') ou (False, 'mensagem de erro').
        """
        sup_geral = self.supervisor_geral
        destinatario = self.supervisor_destinatario
        
        # Não pode atribuir tarefa para si mesmo
        if sup_geral == destinatario:
            return False, 'Um supervisor não pode atribuir tarefa para si mesmo.'
        
        # 1. Supervisor geral de bolsa: pode para qualquer supervisor
        if sup_geral.is_supervisor_geral_bolsa:
            return True, ''
        
        # 2. Supervisor geral de projeto: apenas para responsáveis do projeto vinculado
        if sup_geral.is_supervisor_geral_projeto:
            if not self.projeto:
                return False, 'Supervisor geral de projeto deve vincular a tarefa a um projeto.'
            # Verifica se o destinatário é responsável do projeto
            if not VinculoSupervisorProjeto.objects.filter(
                supervisor=destinatario, projeto=self.projeto
            ).exists():
                return False, 'Destinatário não é responsável deste projeto.'
            return True, ''
        
        return False, 'Apenas supervisores gerais podem criar tarefas para outros supervisores.'

class CalendarioAcademico(models.Model):
    """Período sem expediente do calendário acadêmico: feriado, recesso ou provas finais."""
    class Tipo(models.TextChoices):
        FERIADO = 'FERIADO', 'Feriado'
        RECESSO = 'RECESSO', 'Recesso'
        PROVAS_FINAIS = 'PROVAS_FINAIS', 'Provas Finais'

    descricao = models.CharField(max_length=100, help_text="Ex: Provas Finais 2026.1")
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    data_inicio = models.DateField()
    data_fim = models.DateField(help_text="Para um dia só, repita a data de início.")

    class Meta:
        verbose_name = "Evento do Calendário"
        verbose_name_plural = "Eventos do Calendário"
        ordering = ['data_inicio']

    def clean(self):
        super().clean()
        if self.data_inicio and self.data_fim and self.data_fim < self.data_inicio:
            raise ValidationError({'data_fim': 'Data fim deve ser igual ou posterior à data início.'})

    def __str__(self):
        return f"{self.descricao} ({self.data_inicio:%d/%m/%Y} a {self.data_fim:%d/%m/%Y})"