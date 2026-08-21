from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):
            if request.user.role not in roles:
                return HttpResponseForbidden("Unauthorized: insufficient permissions.")
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


admin_required = role_required('admin')
staff_or_admin_required = role_required('admin', 'staff')
