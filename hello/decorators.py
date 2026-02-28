from django.shortcuts import redirect
from django.contrib import messages
from functools import wraps


def staff_required(view_func):
    """Декоратор для проверки прав доступа к админ-панели"""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('admin_login')

        if not (request.user.is_staff or request.user.is_superuser):
            messages.error(request, 'У вас нет доступа к панели управления')
            return redirect('client_dashboard')

        return view_func(request, *args, **kwargs)

    return wrapper