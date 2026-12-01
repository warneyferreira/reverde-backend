from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from contas.models import Perfil, Usuario


class UsuarioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Usuario
        fields = ("id", "nome", "email", "telefone", "perfil", "validado")
        read_only_fields = fields


class RegistroSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = Usuario
        fields = ("id", "nome", "email", "telefone", "password", "perfil", "validado")
        read_only_fields = ("id", "validado")

    def validate_email(self, value):
        email = value.strip().lower()
        if Usuario.objects.filter(email=email).exists():
            raise serializers.ValidationError("Já existe um usuário com este e-mail.")
        return email

    def validate_perfil(self, value):
        if value == Perfil.ADMIN:
            raise serializers.ValidationError(
                "Não é permitido cadastrar administradores pela API."
            )
        return value

    def create(self, validated_data):
        return Usuario.objects.create_user(**validated_data)


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    default_error_messages = {"no_active_account": "E-mail ou senha inválidos."}

    def validate(self, attrs):
        attrs["email"] = attrs.get("email", "").strip().lower()
        return super().validate(attrs)
