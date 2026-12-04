
from django.utils import timezone

from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError
from django.db import transaction

class Setor(models.Model):
    nome = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.nome


class Bolsa(models.Model):
    nome = models.CharField(max_length=100, unique=True)
    remuneracao = models.DecimalField(max_digits=10, decimal_places=2)
    ativo = models.BooleanField(default=True)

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

    def save(self, *args, **kwargs):
        with transaction.atomic():

            estava_ativo = None

            if self.pk:
                estava_ativo = (
                    Bolsista.objects
                    .filter(pk=self.pk)
                    .values_list('ativo', flat=True)
                    .first()
                )

            super().save(*args, **kwargs)

            if estava_ativo is True and not self.ativo:
                ParticipacaoProjeto.objects.filter(
                    bolsista=self,
                    ativo=True
                ).update(ativo=False)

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
    ativo = models.BooleanField(default=True)
    
    responsaveis = models.ManyToManyField(Supervisor, related_name='projetos_responsaveis')

    def save(self, *args, **kwargs):
        with transaction.atomic():

            estava_ativo = None

            if self.pk:
                estava_ativo = (
                    Projeto.objects
                    .filter(pk=self.pk)
                    .values_list('ativo', flat=True)
                    .first()
                )

            super().save(*args, **kwargs)

            if estava_ativo is True and not self.ativo:
                ParticipacaoProjeto.objects.filter(
                    projeto=self,
                    ativo=True
                ).update(ativo=False)

    def clean_responsaveis(self):
        if not self.pk:
            return

        supervisores_inativos = self.responsaveis.filter(ativo=False)

        if supervisores_inativos.exists():
            raise ValidationError({
                'responsaveis': 'Não é possível vincular supervisores inativos a um projeto.'
            })

    def clean(self):
        super().clean()

        if self.data_inicio and self.data_fim:
            if self.data_fim < self.data_inicio:
                raise ValidationError({
                    'data_fim': 'A data de término não pode ser anterior à data de início.'
                })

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

        if self.projeto_id and not self.projeto.ativo:
            raise ValidationError({
                'projeto': 'Não é possível cadastrar participantes em um projeto inativo.'
            })

        if self.projeto_id and self.projeto.data_fim:
            hoje = timezone.localdate()

            if hoje > self.projeto.data_fim:
                raise ValidationError({
                    'projeto': 'Não é possível cadastrar participantes em um projeto encerrado.'
                })

        if self.bolsista_id and not self.bolsista.ativo:
            raise ValidationError({
                'bolsista': 'Não é possível cadastrar um bolsista inativo em um projeto.'
            })

        if self.bolsista_id and self.tipo == 'REMUNERADO':
            if self.bolsista.bolsa_id is not None:
                raise ValidationError({
                    'tipo': (
                        'Este bolsista recebe Bolsa da Assistência '
                        'Estudantil e não pode ser remunerado em projeto.'
                    )
                })

        if self.tipo == 'REMUNERADO':
            if self.remuneracao is None or self.remuneracao <= 0:
                raise ValidationError({
                    'remuneracao': 'A remuneração deve ser maior que zero.'
                })

        elif self.tipo == 'VOLUNTARIO':
            if self.remuneracao is not None:
                raise ValidationError({
                    'remuneracao': 'Participantes voluntários não podem possuir remuneração.'
                })
        
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['bolsista'],
                condition=Q(tipo='REMUNERADO', ativo=True),
                name='um_projeto_remunerado_ativo_por_bolsista'
            ),

            models.UniqueConstraint(
            fields=['projeto', 'bolsista'],
            name='um_vinculo_por_bolsista_projeto'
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
