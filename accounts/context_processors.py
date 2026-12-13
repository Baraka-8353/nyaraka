from .models import ADMIN, OFFICER, user_role


def roles(request):
    role = user_role(getattr(request, "user", None))
    return {
        "role": role,
        "is_admin": role == ADMIN,
        "can_upload": role in (ADMIN, OFFICER),
    }
