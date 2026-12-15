import os
import sys
import django
from datetime import date, timedelta
from django.utils import timezone

# 1. Configuração do ambiente Django
# Substitua 'seu_projeto.settings' pelo caminho real do seu settings (ex: 'core.settings')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ponto_frequencia.settings')
django.setup()

from django.contrib.auth import get_user_model
from operacional.models import (
    Setor, Bolsa, Supervisor, Bolsista, VinculoSupervisorProjeto,
    VinculoBolsistaBolsa, CategoriaProjeto, Projeto, ParticipacaoProjeto,
    AgendaBolsista, AgendaSupervisor, Frequencia, TarefaBolsista, 
    TarefaSupervisor, CalendarioAcademico
)

User = get_user_model()

def populate():
    print("🚀 Iniciando a população do banco de dados...")

    # ==========================================
    # 1. SETORES
    # ==========================================
    setor_ti, _ = Setor.objects.get_or_create(nome="Tecnologia da Informação")
    setor_rh, _ = Setor.objects.get_or_create(nome="Recursos Humanos")
    setor_pesquisa, _ = Setor.objects.get_or_create(nome="Pesquisa e Desenvolvimento")
    print("✅ Setores criados/verificados.")

    # ==========================================
    # 2. SUPERVISORES (Baseado nas suas credenciais de teste)
    # ==========================================
    supervisores_data = {
        "1000001": {
            "nome": "Ana Geral bolsa",
            "email": "ana@if.edu.br",
            "is_supervisor_geral_bolsa": True,
            "is_supervisor_geral_projeto": False,
            "setor": None,
        },
        "2000001": {
            "nome": "Carlos Ramon",
            "email": "carlos.comum@if.edu.br",
            "is_supervisor_geral_bolsa": False,
            "is_supervisor_geral_projeto": False,
            "setor": setor_ti,
        },
        "4000001": {
            "nome": "Armin Christtopher",
            "email": "armin@if.edu.br",
            "is_supervisor_geral_bolsa": False,
            "is_supervisor_geral_projeto": False,
            "setor": setor_rh,
        },
        "3000001": {
            "nome": "Beatriz",
            "email": "beatriz@if.edu.br",
            "is_supervisor_geral_bolsa": False,
            "is_supervisor_geral_projeto": True,
            "setor": None,
        },
    }

    supervisores = {}
    for matricula, data in supervisores_data.items():
        sup, created = Supervisor.objects.get_or_create(
            matricula=int(matricula),
            defaults={
                "nome": data["nome"],
                "email": data["email"],
                "is_supervisor_geral_bolsa": data["is_supervisor_geral_bolsa"],
                "is_supervisor_geral_projeto": data["is_supervisor_geral_projeto"],
                "setor": data["setor"],
                "ativo": True
            }
        )
        supervisores[matricula] = sup
        if created:
            print(f"   ➕ Supervisor criado: {sup.nome}")

    # ==========================================
    # 3. BOLSISTAS (Matrículas fornecidas)
    # ==========================================
    matriculas_bolsistas = ["20251094040029", "20251094040006", "20251094040005"]
    bolsistas = []
    
    for mat in matriculas_bolsistas:
        # Cria o usuário do Django para satisfazer a propriedade `nome` do model Bolsista
        User.objects.get_or_create(
            username=mat,
            defaults={
                "first_name": f"Bolsista{mat[-2:]}", 
                "email": f"bolsista{mat[-2:]}@if.edu.br"
            }
        )
        
        bolsista, created = Bolsista.objects.get_or_create(
            matricula=int(mat),
            defaults={
                "setor": setor_ti if mat == "20251094040029" else setor_rh,
                "cadastrado_por": supervisores["2000001"] if mat in ["20251094040029", "20251094040006"] else supervisores["4000001"],
                "ativo": True
            }
        )
        bolsistas.append(bolsista)
        if created:
            print(f"   ➕ Bolsista criado: {bolsista.matricula}")

    # ==========================================
    # 4. BOLSAS
    # ==========================================
    bolsa1, _ = Bolsa.objects.get_or_create(
        titulo="Bolsa de Iniciação Científica",
        defaults={
            "remuneracao": 400.00,
            "carga_horaria_semanal": 20,
            "data_inicio": date.today() - timedelta(days=30),
            "data_fim": date.today() + timedelta(days=300),
            "ativo": True
        }
    )
    bolsa1.setores.set([setor_ti, setor_pesquisa])

    bolsa2, _ = Bolsa.objects.get_or_create(
        titulo="Bolsa de Apoio Administrativo",
        defaults={
            "remuneracao": 350.00,
            "carga_horaria_semanal": 15,
            "data_inicio": date.today() - timedelta(days=10),
            "data_fim": date.today() + timedelta(days=150),
            "ativo": True
        }
    )
    bolsa2.setores.set([setor_rh])
    print("✅ Bolsas criadas/verificadas.")

    # ==========================================
    # 5. PROJETOS E CATEGORIAS
    # ==========================================
    cat_pesquisa, _ = CategoriaProjeto.objects.get_or_create(nome="Pesquisa")
    
    projeto1, _ = Projeto.objects.get_or_create(
        nome="Projeto de Inteligência Artificial Aplicada",
        defaults={
            "categoria": cat_pesquisa,
            "descricao": "Desenvolvimento de modelos de IA para otimização de processos internos.",
            "numero_edital": "EDITAL-2023-001",
            "quantidade_bolsistas_remunerados": 2,
            "carga_horaria_semanal": 20,
            "data_inicio": date.today() - timedelta(days=60),
            "data_fim": date.today() + timedelta(days=300),
            "status_do_projeto": "EM_ANDAMENTO"
        }
    )
    # Adiciona Beatriz (Geral Projeto) como responsável
    projeto1.responsaveis.add(supervisores["3000001"])
    
    # Vincula Carlos (Supervisor Comum) ao projeto
    VinculoSupervisorProjeto.objects.get_or_create(
        supervisor=supervisores["2000001"],
        projeto=projeto1
    )
    print("✅ Projetos e categorias criados/verificados.")

    # ==========================================
    # 6. VÍNCULOS (Bolsa e Projeto)
    # ==========================================
    # Bolsista 1 vinculado à Bolsa 1
    VinculoBolsistaBolsa.objects.get_or_create(
        bolsista=bolsistas[0],
        bolsa=bolsa1,
        defaults={
            "remuneracao": 400.00,
            "data_inicio": date.today() - timedelta(days=30),
            "data_fim": date.today() + timedelta(days=300),
            "ativo": True
        }
    )

    # Bolsista 2 vinculado à Bolsa 2
    VinculoBolsistaBolsa.objects.get_or_create(
        bolsista=bolsistas[1],
        bolsa=bolsa2,
        defaults={
            "remuneracao": 350.00,
            "data_inicio": date.today() - timedelta(days=10),
            "data_fim": date.today() + timedelta(days=150),
            "ativo": True
        }
    )

    # Bolsista 3 vinculado ao Projeto 1 (como voluntário para evitar conflito de validação com bolsa ativa)
    ParticipacaoProjeto.objects.get_or_create(
        projeto=projeto1,
        bolsista=bolsistas[2],
        defaults={
            "tipo": "VOLUNTARIO",
            "data_inicio": date.today() - timedelta(days=20),
            "data_fim": date.today() + timedelta(days=200),
            "ativo": True
        }
    )
    print("✅ Vínculos de bolsistas estabelecidos.")

    # ==========================================
    # 7. FREQUÊNCIAS (Exemplo para a data de hoje)
    # ==========================================
    hoje = date.today()
    
    Frequencia.objects.get_or_create(
        bolsista=bolsistas[0],
        data=hoje,
        bolsa=bolsa1,
        defaults={
            "hora_entrada": "08:00:00",
            "hora_saida": "12:00:00",
            "status": "CONCLUIDA",
            "assinatura": False
        }
    )

    Frequencia.objects.get_or_create(
        bolsista=bolsistas[2],
        data=hoje,
        projeto=projeto1,
        defaults={
            "hora_entrada": "14:00:00",
            "status": "EM_ABERTO", # Ainda não bateu saída
            "assinatura": False
        }
    )
    print("✅ Registros de frequência de exemplo criados.")

    # ==========================================
    # 8. AGENDAS E TAREFAS
    # ==========================================
    AgendaBolsista.objects.get_or_create(
        titulo="Entregar relatório parcial",
        data=hoje + timedelta(days=5),
        hora="10:00:00",
        descricao="Enviar relatório de atividades do mês para o supervisor.",
        bolsista=bolsistas[0],
        defaults={"status": "PENDENTE"}
    )

    AgendaSupervisor.objects.get_or_create(
        titulo="Reunião de alinhamento",
        data=hoje + timedelta(days=2),
        hora="09:00:00",
        descricao="Reunião com bolsistas do setor de TI.",
        supervisor=supervisores["2000001"],
        defaults={"status": "PENDENTE"}
    )

    tarefa1, _ = TarefaBolsista.objects.get_or_create(
        titulo="Revisar documentação do projeto",
        descricao="Ler e comentar a documentação atual do sistema.",
        data_limite=timezone.now() + timedelta(days=7),
        prioridade="ALTA",
        status="PENDENTE",
        bolsista=bolsistas[0],
        projeto=projeto1
    )
    tarefa1.supervisores.add(supervisores["3000001"])

    TarefaSupervisor.objects.get_or_create(
        titulo="Avaliar relatórios dos bolsistas",
        descricao="Fazer a avaliação mensal dos relatórios de atividade.",
        data_limite=timezone.now() + timedelta(days=10),
        prioridade="MEDIA",
        status="PENDENTE",
        supervisor_geral=supervisores["1000001"],
        supervisor_destinatario=supervisores["2000001"]
    )
    print("✅ Agendas e tarefas criadas.")

    # ==========================================
    # 9. CALENDÁRIO ACADÊMICO
    # ==========================================
    CalendarioAcademico.objects.get_or_create(
        descricao="Recesso de Fim de Ano",
        tipo="RECESSO",
        data_inicio=date(2026, 12, 20),
        data_fim=date(2027, 1, 5)
    )
    
    CalendarioAcademico.objects.get_or_create(
        descricao="Feriado Nacional",
        tipo="FERIADO",
        data_inicio=date(2026, 12, 25),
        data_fim=date(2026, 12, 25)
    )
    print("✅ Eventos do calendário acadêmico criados.")

    print("\n🎉 Banco de dados populado com sucesso!")

if __name__ == "__main__":
    populate()