# GameGo | EVA04 Programación Backend

Inventario de videojuegos en Django, Django REST Framework, MySQL, JWT y Swagger/OpenAPI. Se conserva la interfaz de EVA03 y sus operaciones CRUD.

## Inicio rápido en Windows (XAMPP + VS Code)

1. Inicia MySQL en XAMPP (no es necesario Apache, salvo para abrir phpMyAdmin).
2. Usa la base existente `gamego`. Si no existe, créala desde phpMyAdmin o SQL: `CREATE DATABASE IF NOT EXISTS gamego CHARACTER SET utf8mb4;`.
3. Abre una terminal en la carpeta del proyecto, donde está `manage.py`. Se recomienda Python 3.12. Si ya tienes un entorno virtual, úsalo.
4. Ejecuta:

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py runserver
```

Si todavía no existe un usuario, ejecuta `python manage.py createsuperuser` antes de `runserver` y elige una clave propia. Un usuario válido de Django sirve para entrar por web, Swagger y Postman. Para demostrar el panel de administración, usa un superusuario.

Por defecto se utiliza MySQL: base `gamego`, usuario `root`, contraseña vacía, host `localhost`, puerto 3306 (configuración local original XAMPP). Si tu configuración es diferente, ajusta variables de entorno `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`. No publiques las credenciales. No se eliminan datos existentes al aplicar las migraciones.

- Sitio: http://127.0.0.1:8000/
- Swagger: http://127.0.0.1:8000/api/swagger/
- Especificación OpenAPI: http://127.0.0.1:8000/api/schema/
- Administración Django: http://127.0.0.1:8000/admin/

## Postman: paso a paso

1. Abre **Postman Desktop** con Django ejecutándose.
2. Pulsa **Import** y selecciona `postman/GameGo_EVA04.postman_collection.json`.
3. Abre la colección **GameGo EVA04 - CRUD y JWT**, pestaña **Variables**.
4. Completa los valores locales de `username` y `password` con las credenciales del usuario Django. Deja `base_url` en `http://127.0.0.1:8000` y guarda.
5. Ejecuta **01 - Login JWT** y comprueba HTTP 200 (devuelve access y refresh).
6. Ejecuta **Run collection** con las 15 solicitudes seleccionadas, en el orden original. No necesitas copiar tokens ni IDs: los scripts los guardan automáticamente.
7. El resultado esperado es **15 requests y 25 assertions correctas**. Captura tu pantalla del Runner y de las respuestas 201, 400, 401 y 204. No publiques tokens ni contraseñas en capturas.

La colección crea un registro nuevo de prueba, verifica cambios y elimina exclusivamente el ID creado en la solicitud 03. No debe ejecutarse contra producción.

| # | Método / caso | HTTP esperado |
|---|---|---|
| 01 | Login JWT | 200 |
| 02 | GET lista | 200 |
| 03 | POST crear | 201 |
| 04 | GET por ID | 200 |
| 05 | PUT actualizar | 200 |
| 06 | GET comprobar cambios | 200 |
| 07 | POST stock negativo | 400 |
| 08 | GET sin token | 401 |
| 09 | GET token inválido | 401 |
| 10 | POST refresh | 200 |
| 11 | DELETE | 204 |
| 12 | GET eliminado | 404 |
| 13 | POST logout | 200 |
| 14 | GET token revocado | 401 |
| 15 | POST refresh revocado | 401 |

## Swagger: demostración

1. Abre Swagger en el navegador.
2. Despliega **POST /api/login/**, pulsa **Try it out**, completa:

```json
{"username":"TU_USUARIO","password":"TU_CLAVE"}
```

3. Pulsa **Execute**. Copia solo el valor de `access` (sin comillas).
4. Pulsa **Authorize** (arriba). Pega el access token sin escribir Bearer; Swagger agrega ese prefijo. Luego **Authorize** y **Close**.
5. Prueba **GET /api/videojuegos/** con Try it out > Execute. Debe devolver 200.
6. Prueba **POST /api/videojuegos/**, con JSON:

```json
{
  "titulo": "Hollow Knight",
  "plataforma": "PC",
  "genero": "Aventura",
  "precio": 12990,
  "stock": 5,
  "fecha_estreno": "2017-02-24"
}
```

7. Copia el ID devuelto en `juego.id`. Úsalo para GET, PUT (cambia stock, por ejemplo a 8) y DELETE. DELETE devuelve 204 sin cuerpo.
8. Prueba POST con stock -1, devuelve 400. En Authorize > Logout quita el token de Swagger y prueba GET: 401. Quitar el token en Swagger NO revoca la sesión del servidor: para revocarla ejecuta **POST /api/logout/** usando el access.
9. Si tu access venció, usa **POST /api/token/refresh/** con `{"refresh":"TU_REFRESH_TOKEN"}` y autoriza el nuevo access.

## Arquitectura y defensa

- **JWT:** login verifica las credenciales de un usuario Django y genera un access token firmado (5 minutos) y un refresh token (24 horas).
- **Access:** se envía en cada llamada protegida como `Authorization: Bearer TOKEN`. El servidor comprueba firma, vencimiento, usuario y que la sesión no esté revocada.
- **Refresh:** permite generar un access nuevo sin volver a escribir la contraseña, si la sesión todavía está vigente. Nunca autoriza directamente el CRUD.
- **Sesión persistente:** la cookie HTTP-only `sessionid` dura 24 horas; corresponde a una sesión que Django almacena en `django_session`. La tabla `app_videojuegos_sesionjwt` registra usuario, ID, identificador JTI del refresh, creación, expiración y estado revocado.
- **Wrapper:** `sesion_requerida` en `decorators.py`, usa `functools.wraps` para conservar metadatos de la vista. Si el usuario no tiene sesión válida, redirige al login antes de entregar HTML.
- **Logout:** marca la sesión como revocada en la BD; tanto access como refresh quedan inutilizables. En admin se pueden revocar sesiones manualmente.
- **ORM:** `Videojuego.objects.create()`, `.save()` y `.delete()` hacen las operaciones de persistencia sin escribir SQL manual. MySQL se configura en settings.py; migrate aplica la estructura.
- **Swagger:** describe operaciones, parámetros, JSON, autenticación Bearer y respuestas HTTP. Swagger UI se sirve con archivos locales (no necesita CDN).
- **Postman:** colección de solicitudes reproducibles, con scripts para comprobar códigos y contenidos, y capturar variables.
- **Validación:** título/plataforma/género obligatorios y de máximo 30 caracteres según interfaz anterior, precio entero positivo, stock entero no negativo, fecha válida YYYY-MM-DD; 400 si falla, 404 si no existe el ID.

## Evidencias reproducibles

```powershell
python manage.py test
python manage.py spectacular --file schema.yaml --validate
```

El comando `test` con MySQL necesita permisos para crear y eliminar una base de datos temporal de pruebas. La alternativa local para comprobar la lógica cuando MySQL no está disponible es:

```powershell
$env:GAMEGO_TEST_SQLITE="1"
python manage.py test
Remove-Item Env:GAMEGO_TEST_SQLITE
```

**Importante:** las pruebas incluidas fueron ejecutadas en la base SQLite aislada del entorno de revisión porque allí no había un servidor MySQL. La configuración predeterminada sigue siendo MySQL; para la entrega, demuestra las tablas y datos en tu MySQL de XAMPP. Los resultados de Newman son una ejecución real de la colección Postman por línea de comandos. El alumno debe repetirla en Postman Desktop para obtener evidencia visual de su propio entorno.

### Producción

Esta es una configuración académica local; no se debe desplegar tal cual. La clave secreta se genera en `.gamego_secret` (ignorada por Git) o se configura vía `DJANGO_SECRET_KEY`. Para producción se requiere HTTPS, secretos propios, hosts permitidos y dependencias actualizadas; el modo debug es solo para desarrollo.
