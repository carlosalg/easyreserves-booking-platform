# Backend de EasyReserves

API en Python 3.11 con FastAPI. Persiste en SQLite durante el desarrollo y tiene un adaptador DynamoDB para staging/producción. Tiene un proveedor de autenticación local para desarrollo y un proveedor Cognito para staging/producción; la autorización por rol/propietario se valida en el backend. El frontend la consume desde React/Vite.

## Instalación y ejecución

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload --env-file ../.env
```

Copia primero `.env.local.example` a `.env` en la raíz. Sin `APP_ENV=local` y `AUTH_PROVIDER=local`, el arranque falla de forma segura.

La API queda en `http://127.0.0.1:8000` y la documentación en `http://127.0.0.1:8000/docs`.

Para cargar variables desde la raíz del repositorio:

```bash
uv run uvicorn app.main:app --reload --env-file ../.env
```

## CORS

El frontend local corre en otro origen. Por defecto se permiten:

- `http://localhost:5173` y `http://127.0.0.1:5173` (Vite dev).
- `http://localhost:4173` y `http://127.0.0.1:4173` (Vite preview).

Se pueden cambiar con la variable `FRONTEND_ORIGINS`, separada por comas, antes de arrancar uvicorn. Las cabeceras `Authorization`, `Idempotency-Key` y `X-Cognito-Id-Token` están permitidas. No se permiten credenciales de navegador porque la API no usa cookies.

## Autenticación y autorización

`AUTH_PROVIDER` selecciona el verificador:

- `local`: solo con `APP_ENV=local`. El backend emite JWT HS256 para tres identidades fijas (`client`, `company`, `admin`). El secreto se genera en `backend/.local/dev-auth-secret` o se toma de `LOCAL_AUTH_SECRET`/`LOCAL_AUTH_SECRET_FILE`.
- `cognito`: obligatorio en staging/producción. La API espera `Authorization: Bearer <access token>`; el ID token viaja aparte en `X-Cognito-Id-Token` solo en `POST /auth/profile` y no se acepta como credencial de autorización.

`app/core/auth.py` valida para Cognito: firma RS256 con JWKS, emisor, expiración, `token_use=access`, `client_id`, scopes y `cognito:groups`. Un token sin grupo reconocido recibe `403`; no se asigna `CLIENT` por defecto. El ID token se valida con la misma JWKS y se exige `token_use=id`, `aud` igual al App Client y el mismo `sub`; solo aporta `email`, `email_verified` y `name`. `app/api/deps.py` carga el perfil local por `auth_subject` y ofrece dependencias para exigir cliente, empresa o administrador, y comprobar propiedad.

El backend no acepta `customer_id`, `company_id`, `role`, `email` ni `email_verified` como fuente de identidad. Las rutas que reciben un ID lo usan solo para localizar el recurso y lo comparan con la cuenta autenticada. `POST /auth/profile` crea el perfil de Cognito y toma correo, verificación y rol de los tokens validados; no acepta esos campos desde el navegador.

Google se integra solo a través de Cognito; la API no recibe tokens de Google ni llama a Google Cloud. Un usuario de Google sin un grupo `CLIENT`, `COMPANY` o `ADMIN` recibe `403`; un correo de Google no verificado no crea perfil ni cambia el correo. La coincidencia de correo con una cuenta existente devuelve `409` y no vincula identidades automáticamente.

`Settings.validate()` impide el arranque si `AUTH_PROVIDER=local` fuera de `APP_ENV=local` o si `AUTH_PROVIDER=cognito` no tiene `COGNITO_REGION`, `COGNITO_USER_POOL_ID` y `COGNITO_APP_CLIENT_ID`. Las rutas `/auth/local/*` solo se registran en local.

La suite cubre login local, tokens, expiración, roles, propiedad, validación de ambientes, transacciones de usuario y validación criptográfica de tokens. No se ejecuta contra AWS ni contra la base SQLite existente.

## Pruebas

```bash
cd backend
uv run pytest
```

La suite cubre reglas de reserva, cancelación, asistencia, perfiles, recomendaciones, CORS, filtrado de datos privados, reservas por cliente y empresa, favoritos, reseñas, finanzas, autenticación local, configuración de ambientes, persistencia SQLite/DynamoDB, concurrencia, idempotencia, ciclo de vida, modelo temporal y transacciones de usuario. Usa SQLite en memoria y dobles de DynamoDB/Cognito.

## Datos de demostración

En `APP_ENV=local` y `AUTH_PROVIDER=local`, `app/services/local_seed.py` carga automáticamente las identidades y los recursos de los tres roles. Los datos se guardan en `backend/.local/easyreserves.sqlite3` y sobreviven a los reinicios; el seed es idempotente y no duplica registros existentes.

## Estructura

- `app/main.py`: crea la aplicación, registra CORS y routers, y expone `handler` para Lambda.
- `app/api/routes/`: endpoints agrupados por recurso.
- `app/core/`: configuración, CORS, validación de JWT y utilidades de fechas.
- `app/models/`: modelos de notificaciones y sus estados.
- `app/repositories/`: contratos e implementaciones SQLite/DynamoDB.
- `app/schemas/`: modelos Pydantic de entrada.
- `app/services/`: reglas de negocio de usuarios, eventos, reservas, empresas, perfiles, recomendaciones, reseñas y favoritos.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/health` | Estado de la API; público |
| GET | `/health/live` | Liveness sin dependencias |
| GET | `/health/ready` | Readiness con comprobación de persistencia |
| GET | `/auth/me` | Perfil local del usuario autenticado |
| POST | `/auth/profile` | Crea el perfil de Cognito desde el token; no acepta rol ni correo |
| GET | `/auth/local/identities` | Identidades de desarrollo; solo `AUTH_PROVIDER=local` |
| POST | `/auth/local/login` | Emite un JWT local; solo `AUTH_PROVIDER=local` |
| GET | `/users/{id}` | Cuenta propia o administración |
| PATCH | `/users/{id}` | Edición propia o administración |
| GET | `/events` | Listado público de eventos |
| GET | `/events/{id}` | Detalle público de un evento |
| POST | `/events` | Creación de eventos; solo `COMPANY` |
| POST | `/events/{event_id}/bookings` | Creación de reservas; solo `CLIENT` |
| POST | `/bookings/{booking_id}/cancel` | Cancelación por el cliente titular; sin `customer_id` en query |
| POST | `/admin/bookings/{booking_id}/cancel` | Excepción administrativa con motivo e idempotencia; solo `ADMIN` |
| GET | `/bookings/{booking_id}/ticket` | Tiquete del titular, la empresa organizadora o `ADMIN` |
| GET | `/clients/{customer_id}/bookings` | Reservas propias o administración |
| GET | `/clients/{customer_id}/favorites` | Favoritos propios; solo `CLIENT` |
| POST | `/clients/{customer_id}/favorites/{event_id}` | Guardar favorito propio |
| DELETE | `/clients/{customer_id}/favorites/{event_id}` | Quitar favorito propio |
| GET | `/clients/{customer_id}/recommendations` | Recomendaciones propias |
| GET | `/companies/{company_id}/dashboard` | Resumen de la empresa propietaria o `ADMIN` |
| GET | `/companies/{company_id}/bookings` | Reservas de la empresa propietaria o `ADMIN` |
| GET | `/companies/{company_id}/finance` | Finanzas de la empresa propietaria o `ADMIN` |
| POST | `/companies/{company_id}/events/{event_id}/expenses` | Gasto de la empresa propietaria o `ADMIN` |
| POST | `/companies/{company_id}/bookings/{booking_id}/attendance` | Asistencia de la empresa propietaria o `ADMIN` |
| GET | `/profiles/{user_id}` | Perfil público sin datos privados |
| GET | `/events/{event_id}/reviews` | Reseñas públicas de un evento |
| POST | `/events/{event_id}/reviews` | Reseña de un cliente con asistencia confirmada |

Las rutas protegidas exigen un token válido y comprueban rol y propiedad. Los IDs de ruta no son identidad: se comparan con la cuenta derivada de `auth_subject` (o del antiguo `cognito_sub`). No hay paginación ni modelos de respuesta completos; están en [docs/STATUS.md](../docs/STATUS.md).

## Reglas actuales

- `quantity` debe ser mayor que 0 y menor o igual a 300.
- `INDIVIDUAL`: mínimo 1, sin descuento.
- `PAREJA`: exactamente 2 personas, 5 % de descuento.
- `FAMILIAR`: mínimo 3, 10 % de descuento.
- `ESCOLAR`: mínimo 20, 20 % de descuento.
- La reserva se rechaza si no hay cupo suficiente.
- La reserva nace `CONFIRMED`; no hay estado de pago.
- Solo el titular cancela una reserva confirmada; se libera el cupo y se registra un movimiento `CANCELLATION` en revisión.
- Solo la empresa organizadora marca la asistencia; la reserva pasa a `COMPLETED`.
- Solo un cliente con una reserva `COMPLETED` puede reseñar, una vez por evento.
- Los gastos se registran con importe positivo y quedan asociados al evento.

## Persistencia

La capa `app/repositories/` tiene contratos en `base.py` y dos implementaciones:

- `sqlite.py`: persistencia local en un archivo SQLite, sin servicios externos.
- `dynamodb.py`: tabla única de DynamoDB con GSIs para los patrones de consulta.

La selección se hace con `PERSISTENCE_PROVIDER=sqlite|dynamodb`. SQLite solo se permite en `APP_ENV=local`; staging y producción exigen DynamoDB. `PERSISTENCE_PROVIDER=sqlite` no es una opción de producción. `SQLITE_BUSY_TIMEOUT_MS` controla la espera ante bloqueos; por defecto son 5000 ms.

SQLite es la alternativa local porque usa la biblioteca estándar de Python, no exige Java ni un contenedor y mantiene el arranque simple. DynamoDB Local sigue siendo posible: `PERSISTENCE_PROVIDER=dynamodb` con `DYNAMODB_ENDPOINT_URL`, pero no es el valor por defecto. La implementación de AWS no se comparte con SQLite; ambas cumplen los mismos contratos.

El seed local es idempotente: crea las tres identidades, dos eventos y una reserva si no existen, y no sobrescribe registros existentes. La base vive en `backend/.local/easyreserves.sqlite3` y está ignorada por Git.

### Concurrencia y transacciones

- SQLite abre transacciones de escritura con `BEGIN IMMEDIATE`, espera hasta `SQLITE_BUSY_TIMEOUT_MS` y usa WAL para permitir lectores concurrentes. El bloqueo de la base protege más de un proceso; el `RLock` de la instancia solo evita trabajo redundante dentro del proceso.
- DynamoDB agrupa la actualización del evento, la reserva, el tiquete, el ledger y la auditoría en `TransactWriteItems`. Las escrituras llevan `ConditionExpression` de versión, estado o cupo; una condición fallida se traduce en `409`.
- Eventos, reservas y usuarios tienen `version`. Las actualizaciones de negocio leen la versión y la envían como condición; una versión vieja no sobrescribe cambios.
- La reserva descuenta cupo y crea sus registros en una sola confirmación. La cancelación cambia la reserva solo si sigue `CONFIRMED`, libera el cupo una vez y registra un único movimiento de cancelación.
- Los duplicados de correo, reseña y favorito se protegen con claves únicas en SQLite y con ítems de bloqueo condicionales en DynamoDB.
- `PersistenceConflictError` se traduce en `409`; `PersistenceBusyError` en `503` para que el cliente reintente.
- La transacción de DynamoDB usa `ClientRequestToken` para que un reintento interno de la misma operación no se duplique.

### Idempotencia

- `Idempotency-Key` es obligatoria en `POST /events`, creación/cancelación de reservas, asistencia y gastos.
- La clave se aísla por usuario y operación; se aceptan 8 a 128 caracteres.
- La huella SHA-256 del contenido distingue un replay de un conflicto.
- SQLite escribe la clave en la misma transacción `BEGIN IMMEDIATE` que la operación.
- DynamoDB incluye el item de idempotencia en el mismo `TransactWriteItems`; la condición `attribute_not_exists(pk) OR expires_at <= :now` evita duplicados.
- La retención es `IDEMPOTENCY_TTL_HOURS` (24 por defecto, entre 1 y 168). DynamoDB usa TTL nativo.
- El cliente genera un UUID por acción y lo conserva en los reintentos; no se guarda en `localStorage`.
- Detalle y códigos HTTP en `docs/IDEMPOTENCY.md`.

### Ciclo de vida

- Los eventos nuevos guardan `starts_at`, `ends_at` y `timezone`; `date` se conserva como alias del inicio.
- El cliente cancela solo sus reservas `CONFIRMED` hasta `CANCELLATION_CUTOFF_HOURS` antes del evento.
- No se cancela una reserva `CANCELLED` ni una `COMPLETED`; tampoco después del inicio.
- La asistencia se permite desde `ATTENDANCE_OPEN_MINUTES_BEFORE` antes del inicio hasta `ends_at`.
- `POST /admin/bookings/{id}/cancel` permite la excepción administrativa, con motivo obligatorio, rol `ADMIN`, idempotencia y auditoría.
- El cliente puede enviar un motivo opcional en `POST /bookings/{id}/cancel`.
- `is_finished` se deriva de `ends_at`. Los eventos antiguos sin finalización real conservan `ends_at=None` y se muestran como no definidos; no se estima una duración.
- La auditoría de cancelación guarda estado anterior/nuevo, motivo, `administrative_exception`, si el evento había comenzado y la fecha límite.

### Notificaciones

- La creación de reserva, cancelación, asistencia y creación de evento registran una notificación dentro de la misma transacción de negocio.
- La tabla SQLite `notifications` y los items DynamoDB `NOTIFICATION#<id>` implementan el Outbox.
- El procesador reclama con lease y versión, reintenta con backoff y no bloquea el resto del lote.
- `LocalNotificationProvider` no usa red. `AwsNotificationProvider` es un adaptador SES deshabilitado por defecto.
- La entrega es al menos una vez; la deduplicación usa una clave estable.
- El procesador local se ejecuta manualmente:

```bash
uv run python -m app.cli.notifications process --limit 20
uv run python -m app.cli.notifications list --owner-id <user-id>
```

- Detalle en `docs/NOTIFICATIONS.md`.

### Observabilidad

- `ObservabilityMiddleware` genera/propaga `X-Correlation-ID`, registra la solicitud y mide latencia/estado.
- Local usa logs de texto; staging/producción usan JSON.
- Métricas locales en memoria y adaptador CloudWatch deshabilitado; fallos de métricas no interrumpen negocio.
- `/health/live` no consulta dependencias; `/health/ready` comprueba persistencia con timeout.
- Las pruebas preparadas están en `tests/test_observability.py`; el detalle, incluidos umbrales de alerta, está en `docs/OBSERVABILITY.md`.

La tabla DynamoDB se declara en `infrastructure/template.yaml` con `PAY_PER_REQUEST`, cifrado, PITR, TTL y tres GSIs. SAM es el propietario de los recursos de aplicación; Terraform solo administra estado y OIDC. Ver `docs/INFRASTRUCTURE.md`. La Lambda recibe permisos de lectura/escritura/consulta y transacciones sobre la tabla y sus índices; no usa credenciales estáticas.

## AWS Lambda

`app/main.py` expone `handler` mediante Mangum. La plantilla `infrastructure/template.yaml` apunta a `app.main.handler` y usa Python 3.11.

## Dependencias

La única fuente de verdad es `pyproject.toml` con `uv.lock`:

```bash
uv add paquete
uv add --dev paquete
uv sync
```

No se versiona `requirements.txt`. Si se necesita empaquetar con AWS SAM, se genera de forma temporal desde el lock y se elimina al terminar:

```bash
uv export --frozen --format requirements-txt --no-hashes --no-dev --output-file requirements.txt
sam build --template ../infrastructure/template.yaml
rm requirements.txt
```

En Windows, `rm` se puede sustituir por `Remove-Item`. El archivo generado está excluido por `.gitignore`; no debe convertirse en una segunda lista de dependencias.

## Pendiente

- Configurar y validar un User Pool real, los grupos y las URLs de callback/logout.
- Añadir pruebas E2E para los flujos generales del contrato actual.
- Probar la suite de concurrencia, idempotencia, ciclo de vida, notificaciones y las transacciones DynamoDB contra AWS o DynamoDB Local.
- Definir el worker de producción y los recursos SES.
- Configurar log groups, alarmas y permisos de CloudWatch cuando exista un entorno de despliegue.
- Decidir si se añade un estado `FINISHED` persistido; `ends_at` ya existe.
- Decidir si `PATCH /users` también requiere `Idempotency-Key`.
- Decidir si se permite más de una reserva del mismo cliente para un evento.
- Representación precisa del dinero.
- Fechas con zona horaria explícita.
- Modelos de respuesta, paginación y errores estables.
- Carga de imágenes en S3.
- Servicios de hospedaje y transporte.
- Edición y despublicación de eventos.
- Contabilidad fiscal, pagos y reembolsos.
