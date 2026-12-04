
from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError

class Setor(models.Model):
    nome = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.nome


class Bolsa(models.Model):
    nome = models.CharField(max_length=100, unique=True)
    remuneracao = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return self.nome


class Supervisor(models.Model):
    nome = models.CharField(max_length=100)
    matricula = models.IntegerField(unique=True)
    email = models.EmailField()
    ativo = models.BooleanField(default=True)
    is_supervisor_geral_bolsa = models.BooleanField(default=False)
    is_supervisor_geral_projeto = models.BooleanField(default=False)
    
    setor = models.ForeignKey(Setor, on_delete=models.PROTECT, related_name='supervisores')

    def __str__(self):
        return self.nome


class Bolsista(models.Model):
    nome = models.CharField(max_length=100)
    matricula = models.IntegerField(unique=True)
    email = models.EmailField()
    cpf = models.CharField(max_length=11, unique=True) #precisa mesmo? ver com vívian
    ativo = models.BooleanField(default=True)

    
    setor = models.ForeignKey(Setor, on_delete=models.PROTECT, related_name='bolsistas')
    bolsa = models.ForeignKey(Bolsa, on_delete=models.PROTECT, related_name='bolsistas', null=True, blank=True)

    
    def clean(self):
        super().clean()

        if not self.supervisor_id or not self.setor_id:
            return

        if not self.supervisor.ativo:
            raise ValidationError({
                'supervisor': 'Não é possível vincular um bolsista a um supervisor inativo.'
            })

        if not self.supervisor.is_supervisor_geral_bolsa:
            if self.supervisor.setor_id != self.setor_id:
                raise ValidationError({
                    'supervisor': 'O supervisor deve pertencer ao mesmo setor do bolsista ou ser Supervisor Geral.'
                })

    def __str__(self):
        return self.nome

class CategoriaProjeto(models.Model):
    nome = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.nome

class Projeto(models.Model):
    categoria = models.ForeignKey(CategoriaProjeto, on_delete=models.PROTECT, related_name='projetos')
    numero_edital = models.CharField(max_length=50)
    nome = models.CharField(max_length=150)
    data_inicio = models.DateField()
    data_fim = models.DateField()
   

    responsaveis = models.ManyToManyField(Supervisor, related_name='projetos_responsaveis')

    def __str__(self):
        return self.nome

class ParticipacaoProjeto(models.Model):

    TIPO_CHOICES = [
        ('REMUNERADO', 'Remunerado'),
        ('VOLUNTARIO', 'Voluntário'),
    ]

    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES)
    ativo = models.BooleanField(default=True)
    remuneracao = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    projeto = models.ForeignKey(Projeto, on_delete=models.PROTECT, related_name='participacoes')
    bolsista = models.ForeignKey(Bolsista, on_delete=models.PROTECT, related_name='participacoes_projetos')

    def clean(self):
        super().clean()

        if self.bolsista_id and self.tipo == 'REMUNERADO':
            if self.bolsista.bolsa_id is not None:
                raise ValidationError({
                    'tipo': (
                        'Este bolsista recebe Bolsa da Assistência '
                        'Estudantil e não pode ser remunerado em projeto.'
                    )
                })
            
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['bolsista'],
                condition=Q(tipo='REMUNERADO', ativo=True),
                name='um_projeto_remunerado_ativo_por_bolsista'
            )
        ]

    def __str__(self):
        return f'{self.bolsista} - {self.projeto}'
    
class HistoricoSetorBolsista(models.Model):
    bolsista = models.ForeignKey(
        Bolsista,
        on_delete=models.PROTECT,
        related_name='historico_setores'
    )
    setor = models.ForeignKey(
        Setor,
        on_delete=models.PROTECT,
        related_name='historico_bolsistas'
    )
    data_inicio = models.DateTimeField(auto_now_add=True)
    data_fim = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['bolsista'],
                condition=Q(data_fim__isnull=True),
                name='um_setor_ativo_por_bolsista'
            )
        ]

    def __str__(self):
        return f'{self.bolsista} - {self.setor}'
