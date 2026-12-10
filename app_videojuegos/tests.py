from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken
from .models import SesionJWT, Videojuego

JUEGO = {'titulo': 'Hollow Knight', 'plataforma': 'PC', 'genero': 'Aventura',
         'precio': 12990, 'stock': 5, 'fecha_estreno': '2017-02-24'}

class GameGoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(username='eva_test', password='PruebaTemporal123!')

    def setUp(self):
        self.api = APIClient()

    def login_api(self):
        r = self.api.post('/api/login/', {'username': 'eva_test', 'password': 'PruebaTemporal123!'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertIn('refresh', r.data)
        self.api.credentials(HTTP_AUTHORIZATION='Bearer ' + r.data['access'])
        return r.data

    def test_crud_persistencia(self):
        self.login_api()
        self.assertEqual(self.api.get('/api/videojuegos/').status_code, 200)
        r = self.api.post('/api/videojuegos/', JUEGO, format='json')
        self.assertEqual(r.status_code, 201)
        pk = r.data['juego']['id']
        self.assertEqual(Videojuego.objects.get(pk=pk).stock, 5)
        url = f'/api/videojuegos/{pk}/'
        self.assertEqual(self.api.get(url).data['titulo'], JUEGO['titulo'])
        self.assertEqual(self.api.put(url, {**JUEGO, 'stock': 8}, format='json').status_code, 200)
        self.assertEqual(Videojuego.objects.get(pk=pk).stock, 8)
        self.assertEqual(self.api.delete(url).status_code, 204)
        self.assertEqual(self.api.get(url).status_code, 404)
        self.assertFalse(Videojuego.objects.filter(pk=pk).exists())

    def test_validaciones(self):
        self.login_api()
        for cambios in [{'stock': -1}, {'precio': 0}, {'titulo': ''}, {'fecha_estreno': '2026-02-30'}, {'precio': True}]:
            with self.subTest(cambios=cambios):
                self.assertEqual(self.api.post('/api/videojuegos/', {**JUEGO, **cambios}, format='json').status_code, 400)
        self.assertEqual(Videojuego.objects.count(), 0)

    def test_token_ausente_invalido_y_expirado(self):
        self.assertEqual(self.api.get('/api/videojuegos/').status_code, 401)
        self.api.credentials(HTTP_AUTHORIZATION='Bearer invalido')
        self.assertEqual(self.api.get('/api/videojuegos/').status_code, 401)
        tokens = self.login_api()
        token = AccessToken(tokens['access'])
        token.set_exp(from_time=timezone.now()-timedelta(minutes=10))
        self.api.credentials(HTTP_AUTHORIZATION='Bearer '+str(token))
        self.assertEqual(self.api.get('/api/videojuegos/').status_code, 401)

    def test_refresh_logout_revocacion(self):
        tokens = self.login_api()
        r = self.api.post('/api/token/refresh/', {'refresh': tokens['refresh']}, format='json')
        self.assertEqual(r.status_code, 200)
        self.api.credentials(HTTP_AUTHORIZATION='Bearer '+r.data['access'])
        self.assertEqual(self.api.get('/api/videojuegos/').status_code, 200)
        self.assertEqual(self.api.post('/api/logout/').status_code, 200)
        self.assertTrue(SesionJWT.objects.get(usuario=self.user).revocada)
        self.assertEqual(self.api.get('/api/videojuegos/').status_code, 401)
        self.assertEqual(self.api.post('/api/token/refresh/', {'refresh': tokens['refresh']}, format='json').status_code, 401)

    def test_login_incorrecto(self):
        self.assertEqual(self.api.post('/api/login/', {'username': 'eva_test', 'password': 'incorrecta'}, format='json').status_code, 401)

    def test_sesion_expirada(self):
        self.login_api()
        SesionJWT.objects.update(expira=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.api.get('/api/videojuegos/').status_code, 401)

    def test_sesion_web_cookie_persistente_wrapper_logout(self):
        web = Client(enforce_csrf_checks=True)
        for url in ['/videojuegos/', '/crear/', '/detalle/1/', '/editar/1/', '/eliminar/1/']:
            self.assertRedirects(web.get(url), '/')
        web.get('/')
        csrf = web.cookies['csrftoken'].value
        self.assertEqual(web.post('/web/login/', {'username':'eva_test','password':'PruebaTemporal123!'},
                                  content_type='application/json', HTTP_X_CSRFTOKEN=csrf).status_code, 200)
        self.assertEqual(web.cookies['sessionid']['max-age'], 86400)
        reabierto = Client()
        reabierto.cookies['sessionid'] = web.cookies['sessionid'].value
        self.assertEqual(reabierto.get('/videojuegos/').status_code, 200)
        access = reabierto.get('/web/access/').json()['access']
        self.assertEqual(reabierto.get('/api/videojuegos/', HTTP_AUTHORIZATION='Bearer '+access).status_code, 200)
        self.assertEqual(reabierto.post('/api/logout/', HTTP_AUTHORIZATION='Bearer '+access).status_code, 200)
        self.assertRedirects(reabierto.get('/videojuegos/'), '/')
        self.assertEqual(reabierto.get('/web/access/').status_code, 401)

    def test_swagger_schema(self):
        self.assertEqual(self.client.get('/api/swagger/').status_code, 200)
        r = self.client.get('/api/schema/', HTTP_ACCEPT='application/vnd.oai.openapi+json')
        self.assertEqual(r.status_code, 200)
        schema = r.json()
        self.assertEqual(schema['components']['securitySchemes']['jwtAuth']['scheme'], 'bearer')
        self.assertEqual(set(schema['paths']['/api/videojuegos/{id}/']), {'get','put','delete'})
