from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin

from contas.forms import UsuarioChangeForm, UsuarioCreationForm
from contas.models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    add_form = UsuarioCreationForm
    form = UsuarioChangeForm
    model = Usuario
    ordering = ("email",)
    list_display = (
        "email",
        "nome",
        "perfil",
        "telefone",
        "validado",
        "is_active",
        "is_staff",
    )
    list_filter = ("perfil", "validado", "is_active", "is_staff")
    search_fields = ("email", "nome", "telefone")
    readonly_fields = ("last_login", "date_joined")
    fieldsets = (
        (None, {"fields": ("email", "password", "nova_senha")}),
        (
            "Dados pessoais",
            {"fields": ("nome", "telefone", "perfil", "validado")},
        ),
        (
            "Permissões",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Datas", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "nome",
                    "telefone",
                    "perfil",
                    "validado",
                    "is_active",
                    "is_staff",
                    "password1",
                    "password2",
                ),
            },
        ),
    )
    actions = ("validar_usuarios", "bloquear_usuarios", "desbloquear_usuarios")

    @admin.action(description="Validar cadastros selecionados")
    def validar_usuarios(self, request, queryset):
        total = queryset.update(validado=True)
        self.message_user(request, f"{total} usuário(s) validado(s).", messages.SUCCESS)

    @admin.action(description="Bloquear usuários selecionados")
    def bloquear_usuarios(self, request, queryset):
        total = queryset.exclude(is_superuser=True).update(is_active=False)
        self.message_user(request, f"{total} usuário(s) bloqueado(s).", messages.SUCCESS)

    @admin.action(description="Desbloquear usuários selecionados")
    def desbloquear_usuarios(self, request, queryset):
        total = queryset.update(is_active=True)
        self.message_user(
            request, f"{total} usuário(s) desbloqueado(s).", messages.SUCCESS
        )
