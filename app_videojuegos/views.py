from datetime import datetime


from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie, csrf_protect
from django.views.decorators.http import require_POST, require_GET
from django.views.decorators.cache import never_cache
import json
from django.contrib.auth import authenticate, login, logout

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework.exceptions import AuthenticationFailed
from drf_spectacular.utils import extend_schema, OpenApiExample, OpenApiResponse
from .authentication import SessionJWTAuthentication, crear_tokens, renovar_access, sesion_activa
from .decorators import sesion_requerida
from .serializers import (
    LoginSerializer, TokensSerializer, RefreshSerializer, AccessSerializer,
    ErrorSerializer, DetailErrorSerializer, MensajeSerializer, VideojuegoSerializer,
    VideojuegoCreadoSerializer, VideojuegoActualizadoSerializer,
)

from .models import Videojuego, SesionJWT


def respuestas(esquemas):
    """Agrega descripciones de códigos HTTP a la especificación OpenAPI."""
    descripciones = {
        200: 'Solicitud procesada correctamente.',
        201: 'Videojuego creado y persistido.',
        204: 'Videojuego eliminado; respuesta sin cuerpo.',
        400: 'JSON incorrecto, datos faltantes o validación de negocio fallida.',
        401: 'Credenciales o JWT ausente, inválido, vencido o revocado.',
        404: 'Videojuego no encontrado.',
    }
    return {codigo: OpenApiResponse(response=esquema, description=descripciones[codigo])
            for codigo, esquema in esquemas.items()}


@ensure_csrf_cookie
@never_cache
def login_pagina(request):
    if request.user.is_authenticated and sesion_activa(request.session.get('jwt_sid'), request.user.pk):
        return redirect('listar_juegos')
    return render(request, 'app_videojuegos/login.html')


@sesion_requerida
def listar_juegos(request):
    return render(request, 'app_videojuegos/listar_juegos.html')


@sesion_requerida
def crear_juego(request):
    return render(request, 'app_videojuegos/crear_juego.html')


@sesion_requerida
def detalle_juego(request, id):
    return render(request, 'app_videojuegos/detalle_juego.html')


@sesion_requerida
def editar_juego(request, id):
    return render(request, 'app_videojuegos/editar_juego.html')


@sesion_requerida
def eliminar_juego(request, id):
    return render(request, 'app_videojuegos/eliminar_juego.html')


# Agregado para la rúbrica: tipos, formatos y reglas del inventario.
def validar_videojuego(datos):
    if not isinstance(datos, dict):
        return 'Debes enviar un objeto JSON con los datos del videojuego.'

    for campo, limite in [('titulo', 30), ('plataforma', 30), ('genero', 30)]:
        valor = datos.get(campo)
        if not isinstance(valor, str) or not valor.strip():
            return f'El campo {campo} debe ser un texto obligatorio.'
        if len(valor.strip()) > limite:
            return f'El campo {campo} admite como máximo {limite} caracteres.'

    for campo, minimo in [('precio', 1), ('stock', 0)]:
        valor = datos.get(campo)
        if type(valor) not in (str, int):
            return f'El campo {campo} debe ser un número entero.'
        if isinstance(valor, str) and (not valor.isascii() or not valor.isdigit()):
            return f'El campo {campo} solo admite dígitos del 0 al 9, sin puntos, signos ni espacios.'
        try:
            numero = int(valor)
        except (ValueError, TypeError):
            return f'El campo {campo} debe ser un número entero.'
        if numero < minimo or numero > 2147483647:
            return f'El campo {campo} debe estar entre {minimo} y 2147483647.'

    fecha = datos.get('fecha_estreno')
    if not isinstance(fecha, str):
        return 'La fecha de estreno es obligatoria y debe usar AAAA-MM-DD.'
    try:
        fecha_validada = datetime.strptime(fecha, '%Y-%m-%d').date()
    except ValueError:
        return 'La fecha de estreno debe ser una fecha real con formato AAAA-MM-DD.'
    if fecha_validada.isoformat() != fecha or fecha_validada.year < 1000:
        return 'La fecha debe usar AAAA-MM-DD y un año entre 1000 y 9999.'

    return None


def autenticar(datos):
    if not isinstance(datos, dict):
        return None, 'Debes enviar un objeto JSON.', 400
    username, password = datos.get('username'), datos.get('password')
    if not isinstance(username, str) or not username.strip() or not isinstance(password, str) or not password:
        return None, 'Usuario y contraseña obligatorios.', 400
    usuario = authenticate(username=username, password=password)
    if usuario is None:
        return None, 'Usuario o contraseña incorrectos.', 401
    return usuario, None, 200


@require_POST
@csrf_protect
@never_cache
def login_web(request):
    try:
        datos = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'error': 'JSON inválido.'}, status=400)
    usuario, error, codigo = autenticar(datos)
    if error:
        return JsonResponse({'error': error}, status=codigo)
    anterior = request.session.get('jwt_sid')
    if request.user.is_authenticated and anterior:
        SesionJWT.objects.filter(pk=anterior, usuario=request.user).update(revocada=True)
    login(request, usuario)
    tokens, sesion = crear_tokens(usuario)
    request.session['jwt_sid'] = sesion.pk
    request.session['jwt_refresh'] = tokens['refresh']
    request.session.set_expiry(86400)
    return JsonResponse({'mensaje': 'Autenticación correcta.'})


@require_GET
@never_cache
def access_web(request):
    if not request.user.is_authenticated or not sesion_activa(request.session.get('jwt_sid'), request.user.pk):
        logout(request)
        return JsonResponse({'error': 'Sesión inválida.'}, status=401)
    try:
        access = renovar_access(request.session.get('jwt_refresh', ''))
    except (TokenError, AuthenticationFailed):
        logout(request)
        return JsonResponse({'error': 'Sesión expirada o revocada.'}, status=401)
    return JsonResponse({'access': access})


class LoginAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(tags=['Autenticación'], summary='Iniciar sesión y obtener JWT',
        request=LoginSerializer, responses=respuestas({200: TokensSerializer, 400: ErrorSerializer, 401: ErrorSerializer}))
    def post(self, request):
        usuario, error, codigo = autenticar(request.data)
        if error:
            return Response({'error': error}, status=codigo)
        tokens, _ = crear_tokens(usuario)
        return Response({'mensaje': 'Autenticación correcta', 'usuario': usuario.username, **tokens})


class RefreshAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(tags=['Autenticación'], summary='Renovar access token',
        request=RefreshSerializer, responses=respuestas({200: AccessSerializer, 400: ErrorSerializer, 401: ErrorSerializer}))
    def post(self, request):
        refresh = request.data.get('refresh') if isinstance(request.data, dict) else None
        if not isinstance(refresh, str) or not refresh:
            return Response({'error': 'Refresh token obligatorio.'}, status=400)
        try:
            access = renovar_access(refresh)
        except (TokenError, AuthenticationFailed):
            return Response({'error': 'Refresh inválido, vencido o revocado.'}, status=401)
        return Response({'access': access})


class VideojuegosApiView(APIView):

    authentication_classes = [SessionJWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Videojuegos"], operation_id="videojuegos_listar", summary="Listar videojuegos", responses=respuestas({200: VideojuegoSerializer(many=True), 401: DetailErrorSerializer}))

    def get(self, request):

        juegos = Videojuego.objects.all()

        datos = []

        for juego in juegos:
            datos.append({
               'id': juego.id,
               'titulo': juego.titulo,
               'plataforma': juego.plataforma,
               'genero': juego.genero,
               'precio': juego.precio,
               'stock': juego.stock,
               'fecha_estreno': juego.fecha_estreno, 
            }) 
        return Response(datos, status=status.HTTP_200_OK)
        
    
    @extend_schema(tags=["Videojuegos"], summary="Crear videojuego", request=VideojuegoSerializer,
        responses=respuestas({201: VideojuegoCreadoSerializer, 400: ErrorSerializer, 401: DetailErrorSerializer}),
        examples=[OpenApiExample("Videojuego válido", value={"titulo":"Hollow Knight","plataforma":"PC","genero":"Aventura","precio":12990,"stock":5,"fecha_estreno":"2017-02-24"}, request_only=True)])
    def post(self, request):

        # recibir los datos enviados por el cliente

        error = validar_videojuego(request.data)
        if error:
            return Response({'error': error}, status=status.HTTP_400_BAD_REQUEST)

        titulo = request.data.get('titulo').strip()
        plataforma = request.data.get('plataforma').strip()
        genero = request.data.get('genero').strip()
        precio = int(request.data.get('precio'))
        stock = int(request.data.get('stock'))
        fecha_estreno = datetime.strptime(request.data.get('fecha_estreno'), '%Y-%m-%d').date()

        
        juego = Videojuego.objects.create(
            titulo=titulo, 
            plataforma=plataforma,
            genero=genero,
            precio=precio,
            stock=stock,
            fecha_estreno=fecha_estreno,
        )

        #Devolver el videojuego

        return Response({
            'mensaje':'Videojuego creado correctamente',
            'juego':{
                'id':juego.id,
                'titulo': juego.titulo,
                'plataforma': juego.plataforma,
                'genero': juego.genero,
                'precio': juego.precio,
                'stock': juego.stock,
                'fecha_estreno': juego.fecha_estreno,
            }

        }, status=status.HTTP_201_CREATED)
    
class VideojuegoDetalleApiView(APIView):

    authentication_classes= [SessionJWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Videojuegos"], operation_id="videojuegos_detalle", summary="Consultar por ID", responses=respuestas({200: VideojuegoSerializer, 401: DetailErrorSerializer, 404: DetailErrorSerializer}))
    def get(self, request, id):
        juego = get_object_or_404(Videojuego, id=id)

        return Response({
            'id':juego.id,
            'titulo':juego.titulo,
            'plataforma': juego.plataforma,
            'genero': juego.genero,
            'precio': juego.precio,
            'stock': juego.stock,
            'fecha_estreno': juego.fecha_estreno,
        }, status=status.HTTP_200_OK)

    @extend_schema(tags=["Videojuegos"], summary="Eliminar videojuego", responses=respuestas({204: None, 401: DetailErrorSerializer, 404: DetailErrorSerializer}))
    def delete(self, request, id):
        juego = get_object_or_404(Videojuego, id=id)
        juego.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)


    @extend_schema(tags=["Videojuegos"], summary="Actualizar videojuego", request=VideojuegoSerializer, responses=respuestas({200: VideojuegoActualizadoSerializer, 400: ErrorSerializer, 401: DetailErrorSerializer, 404: DetailErrorSerializer}))
    def put(self, request, id):
        juego = get_object_or_404(Videojuego, id=id)

        error = validar_videojuego(request.data)
        if error:
            return Response({'error': error}, status=status.HTTP_400_BAD_REQUEST)

        titulo = request.data.get('titulo').strip() 
        plataforma = request.data.get('plataforma').strip()
        genero = request.data.get('genero').strip()
        precio = int(request.data.get('precio'))
        stock = int(request.data.get('stock'))
        fecha_estreno = datetime.strptime(request.data.get('fecha_estreno'), '%Y-%m-%d').date() 


        juego.titulo = titulo
        juego.plataforma = plataforma
        juego.genero = genero
        juego.precio = precio
        juego.stock = stock
        juego.fecha_estreno = fecha_estreno
        juego.save()

        return Response({
          'mensaje': 'Videojuego actualizado correctamente',
          'id': juego.id,
          'titulo': juego.titulo,
          'plataforma': juego.plataforma,
          'genero': juego.genero,
          'precio': juego.precio,
          'stock': juego.stock,
          'fecha_estreno': juego.fecha_estreno,
        }, status=status.HTTP_200_OK)
            


class LogoutAPIView(APIView):
    authentication_classes = [SessionJWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Autenticación"], summary="Cerrar y revocar sesión", request=None,
        responses=respuestas({200: MensajeSerializer, 401: DetailErrorSerializer}))
    def post(self, request):
        sid = request.auth['sid']
        SesionJWT.objects.filter(pk=sid, usuario=request.user).update(revocada=True)
        if request.session.get('jwt_sid') == sid:
            logout(request._request)
        return Response({'mensaje': 'Sesión cerrada correctamente.'}, status=status.HTTP_200_OK)
