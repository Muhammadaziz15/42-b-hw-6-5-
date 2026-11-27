from rest_framework.permissions import BasePermission, SAFE_METHODS


EDITOR_GROUP = "Редакторы"
READER_GROUP = "Читатели"


class IsEditorOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return bool(
            request.user
            and request.user.is_authenticated
            and (
                request.user.is_superuser
                or request.user.groups.filter(name=EDITOR_GROUP).exists()
            )
        )