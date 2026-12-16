

from flask import redirect


# MIXIN DE AUTENTICAÇÃO
class LoginNecessarioMixin:
    """Mixin para proteger views que requerem login via sessão"""
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('users:login')
        
        if not request.session.get('tipo_usuario') or not request.session.get('usuario_id'):
            return redirect('users:login')
        
        return super().dispatch(request, *args, **kwargs)