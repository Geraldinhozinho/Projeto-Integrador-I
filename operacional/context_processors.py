from .models import Aviso


def notificacoes(request):

    if not request.user.is_authenticated:
        return {'quantidade_avisos': 0}

    quantidade = Aviso.objects.exclude(
        visualizacoes__usuario=request.user
    ).count()

    return {'quantidade_avisos': quantidade}