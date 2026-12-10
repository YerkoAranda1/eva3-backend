from rest_framework import serializers


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})


class TokensSerializer(serializers.Serializer):
    mensaje = serializers.CharField()
    usuario = serializers.CharField()
    access = serializers.CharField()
    refresh = serializers.CharField()


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class AccessSerializer(serializers.Serializer):
    access = serializers.CharField()


class ErrorSerializer(serializers.Serializer):
    error = serializers.CharField()


class DetailErrorSerializer(serializers.Serializer):
    detail = serializers.CharField()


class MensajeSerializer(serializers.Serializer):
    mensaje = serializers.CharField()


class VideojuegoSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    titulo = serializers.CharField(max_length=30)
    plataforma = serializers.CharField(max_length=30)
    genero = serializers.CharField(max_length=30)
    precio = serializers.IntegerField(min_value=1, max_value=2147483647)
    stock = serializers.IntegerField(min_value=0, max_value=2147483647)
    fecha_estreno = serializers.DateField()


class VideojuegoCreadoSerializer(serializers.Serializer):
    mensaje = serializers.CharField()
    juego = VideojuegoSerializer()


class VideojuegoActualizadoSerializer(VideojuegoSerializer):
    mensaje = serializers.CharField()
