"""Role checks for request handlers."""

from functools import wraps

ROLE_RANK = {"clerk": 1, "manager": 2, "admin": 3}


class Forbidden(Exception):
    pass


def require_role(minimum):
    """Allow the handler only for signed-in users with at least `minimum` role."""

    def decorator(handler):
        @wraps(handler)
        def wrapper(request, *args, **kwargs):
            user = request.get("user")
            if not user:
                return 401, {"error": "sign-in required"}
            if ROLE_RANK.get(user.get("role"), 0) < ROLE_RANK[minimum]:
                return 403, {"error": "not allowed"}
            return handler(request, *args, **kwargs)

        return wrapper

    return decorator
