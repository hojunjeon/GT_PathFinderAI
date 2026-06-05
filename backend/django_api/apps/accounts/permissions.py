from rest_framework.permissions import BasePermission


class IsServiceUser(BasePermission):
    message = "로그인이 필요합니다."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated)
