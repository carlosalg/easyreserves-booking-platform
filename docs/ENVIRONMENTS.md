# Ambientes de EasyReserves

EasyReserves separa el desarrollo local de los ambientes reales. El backend es la autoridad: aunque el frontend tenga una configuración equivocada, el backend rechaza el proveedor local fuera de `APP_ENV=local`.

| Dimensión | Local | Staging | Producción |
|---|---|---|---|
| `APP_ENV` | `local` | `staging` | `production` |
| `AUTH_PROVIDER` | `local` | `cognito` obligatorio | `cognito` obligatorio |
| Identidad | Catálogo fijo del backend | Cognito User Pool de staging | Cognito User Pool de producción |
| Token | JWT HS256 emitido por el backend local | Access token Cognito RS256 | Access token Cognito RS256 |
| Frontend | `VITE_APP_ENV=local`, `VITE_AUTH_PROVIDER=local` | `VITE_APP_ENV=staging`, `VITE_AUTH_PROVIDER=cognito` | `VITE_APP_ENV=production`, `VITE_AUTH_PROVIDER=cognito` |
| Cognito | No necesario | Real, separado | Real, separado |
| Google | No disponible | Opcional, vía Cognito | Opcional, vía Cognito |
| Persistencia | SQLite local (`PERSISTENCE_PROVIDER=sqlite`) | DynamoDB (`PERSISTENCE_PROVIDER=dynamodb`) | DynamoDB (`PERSISTENCE_PROVIDER=dynamodb`) |
| Datos | Archivo local + seed idempotente | Tabla DynamoDB de staging | Tabla DynamoDB de producción |
| AWS | No se usa | Preparado, no desplegado | Preparado, no desplegado |
| Infraestructura de app | No aplica | SAM `easyreserves-staging` | SAM `easyreserves-production` |
| Terraform | No aplica | rol OIDC + state key | rol OIDC + state key |

## Desarrollo local

1. Copiar los ejemplos:

   ```bash
   cp .env.local.example .env
   cp frontend/.env.local.example frontend/.env
   ```

2. Instalar dependencias:

   ```bash
   pnpm --dir frontend install
   cd backend
   uv sync
   cd ..
   ```

3. Arrancar:

   ```bash
   pnpm dev
   ```

4. Abrir `http://127.0.0.1:5173/ingresar` y elegir una identidad.

No hace falta crear un User Pool. El backend local genera `backend/.local/dev-auth-secret` la primera vez que emite un token. Ese archivo está ignorado por Git y no debe compartirse ni reutilizarse en Cognito.

El valor por defecto del backend es fail-closed: sin `.env` explícito no arranca en modo local. Copia `.env.local.example`; no ejecutes producción con un `.env` local.

### Identidades locales

| Clave | Rol | Perfil | Recursos iniciales |
|---|---|---|---|
| `client` | `CLIENT` | Valentina Ríos | Una reserva de pareja en “Noche de jazz en el centro” |
| `company` | `COMPANY` | Casa Nómada Eventos | Dos eventos publicados |
| `admin` | `ADMIN` | Administración local | Acceso administrativo; sin panel visual todavía |

Los IDs son fijos para que los recursos de desarrollo sean reconocibles. Los datos se cargan al arrancar el backend local y se guardan en `backend/.local/easyreserves.sqlite3`; sobreviven a los reinicios. Si se borra el archivo, el seed los recrea sin duplicar los existentes. Las reservas usan transacciones SQLite y no dependen de un lock de proceso como única protección.

## Staging

- `APP_ENV=staging`
- `AUTH_PROVIDER=cognito`
- `PERSISTENCE_PROVIDER=dynamodb`
- `DYNAMODB_TABLE_NAME` y `AWS_REGION` de staging
- `COGNITO_*` del User Pool de staging
- `FRONTEND_ORIGINS` del dominio de staging
- Frontend con `VITE_APP_ENV=staging` y `VITE_AUTH_PROVIDER=cognito`
- Google opcional: `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` como secretos del GitHub Environment y `VITE_COGNITO_GOOGLE_ENABLED=true` solo después de desplegar el IdP

No definir `LOCAL_AUTH_*` ni usar el User Pool de producción. La plantilla SAM declara Cognito, pero no se despliega desde este repositorio.

La infraestructura de staging usa el stack SAM `easyreserves-staging`, el rol OIDC `easyreserves-staging-github-deploy` y la clave de estado `easyreserves/staging/terraform.tfstate`. El estado de Terraform no está en Git.

## Producción

- `APP_ENV=production`
- `AUTH_PROVIDER=cognito`
- `PERSISTENCE_PROVIDER=dynamodb`
- `DYNAMODB_TABLE_NAME` y `AWS_REGION` de producción
- `COGNITO_*` del User Pool de producción
- `FRONTEND_ORIGINS` del dominio real, sin comodines
- Frontend con `VITE_APP_ENV=production` y `VITE_AUTH_PROVIDER=cognito`
- Google opcional: `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` como secretos del GitHub Environment y `VITE_COGNITO_GOOGLE_ENABLED=true` solo después de desplegar el IdP

El backend falla al arrancar si `AUTH_PROVIDER=local` en staging o producción, si falta la configuración de Cognito o si el proveedor no es reconocido. Las rutas `/auth/local/*` solo se registran en modo local.

También falla si `PERSISTENCE_PROVIDER=sqlite` fuera de local o si DynamoDB no tiene `DYNAMODB_TABLE_NAME`. El detalle de tablas, GSIs y variables está en [PERSISTENCE.md](PERSISTENCE.md).

Producción usa el stack SAM `easyreserves-production`, el rol OIDC `easyreserves-production-github-deploy` y la clave `easyreserves/production/terraform.tfstate`. La protección de eliminación de Cognito y DynamoDB, la retención de logs y el estado remoto se revisan antes de cualquier despliegue. No hay una cuenta de producción desplegada.

## Variables

### Backend

- `APP_ENV`: `local`, `staging` o `production`.
- `AUTH_PROVIDER`: `local` o `cognito`.
- `FRONTEND_ORIGINS`: allowlist de CORS.
- `COGNITO_REGION`, `COGNITO_USER_POOL_ID`, `COGNITO_APP_CLIENT_ID` (staging/producción).
- `COGNITO_REQUIRED_SCOPES`: por defecto `openid`.
- `PERSISTENCE_PROVIDER`: `sqlite` en local o `dynamodb` en staging/producción.
- `SQLITE_PATH`: archivo local; por defecto `.local/easyreserves.sqlite3`.
- `SQLITE_BUSY_TIMEOUT_MS`: espera ante bloqueos SQLite; por defecto 5000.
- `IDEMPOTENCY_TTL_HOURS`: retención de claves de idempotencia; por defecto 24, entre 1 y 168.
- `CANCELLATION_CUTOFF_HOURS`: horas antes del evento para cancelar; por defecto 24, entre 0 y 168.
- `ATTENDANCE_OPEN_MINUTES_BEFORE`: antelación de la asistencia; por defecto 120, entre 0 y 10080.
- `DYNAMODB_TABLE_NAME` y `AWS_REGION`: obligatorios con DynamoDB.
- `NOTIFICATION_PROVIDER`: `local` en local; `aws` en staging/producción.
- `NOTIFICATION_MAX_ATTEMPTS`: 1–20; predeterminado 5.
- `NOTIFICATION_RETRY_BASE_SECONDS`: 1–3600; predeterminado 30.
- `NOTIFICATION_RETRY_MAX_SECONDS`: 1–86400; predeterminado 3600.
- `NOTIFICATION_PROCESSING_LEASE_SECONDS`: 30–3600; predeterminado 300.
- `NOTIFICATION_BATCH_SIZE`: 1–100; predeterminado 20.
- `NOTIFICATION_AWS_ENABLED`: deshabilitado por defecto.
- `NOTIFICATION_AWS_REGION` y `NOTIFICATION_AWS_SENDER`: necesarios solo si se habilita SES.
- `LOG_LEVEL` y `LOG_FORMAT`: nivel y formato `text`/`json`.
- `METRICS_PROVIDER`, `METRICS_ENABLED`: `local`/`cloudwatch` y activación.
- `HEALTH_CHECK_ENABLED`, `HEALTH_CHECK_TIMEOUT_SECONDS`: health checks y timeout.
- `CLOUDWATCH_ENABLED`, `CLOUDWATCH_NAMESPACE`, `SERVICE_NAME`: preparación CloudWatch.
- `CLOUDWATCH_ENABLED=true` se rechaza en local; no crea recursos.

`ATTENDANCE_CLOSE_HOURS_AFTER` fue eliminado: la asistencia se cierra con `ends_at`.

El Outbox se procesa manualmente en local; no se inicia un worker desde `pnpm dev`. Staging/producción usan el adaptador SES deshabilitado hasta configurar recursos reales.
- `DYNAMODB_ENDPOINT_URL`: opcional para DynamoDB Local.
- `LOCAL_AUTH_TTL_MINUTES`: opcional, por defecto 480.
- `LOCAL_AUTH_SECRET` o `LOCAL_AUTH_SECRET_FILE`: opcionales; si no se definen, se genera un secreto local.

### Frontend

- `VITE_APP_ENV`: `local`, `staging` o `production`.
- `VITE_AUTH_PROVIDER`: `local` o `cognito`.
- `VITE_API_URL`.
- `VITE_COGNITO_*`: solo para Cognito.
- `VITE_COGNITO_GOOGLE_ENABLED`: `true` solo cuando el IdP Google ya está configurado y desplegado en Cognito.

Despliegue SAM (no son variables de runtime del backend):

- `GoogleClientId` y `GoogleClientSecret`: opcionales y conjuntos; el secreto se pasa desde `GOOGLE_CLIENT_SECRET` del GitHub Environment.

## Protecciones

- `AUTH_PROVIDER=local` no se acepta fuera de `APP_ENV=local`.
- El emisor, la audiencia y el secreto local son distintos de Cognito.
- El token local no pasa la validación de Cognito y viceversa.
- El frontend no muestra el selector local si `VITE_APP_ENV` no es `local`.
- Los roles locales están definidos en el backend; el navegador solo elige una identidad existente.
- Los roles de Cognito salen de `cognito:groups`; un token sin grupo reconocido recibe `403`.

## Limitaciones

- SQLite es la persistencia local; no es el motor de producción.
- Las transacciones SQLite protegen varias instancias sobre el mismo archivo, no varias máquinas.
- La clave de idempotencia vive en memoria del cliente; una recarga de página la pierde.
- Los eventos antiguos sin `ends_at` muestran una finalización no definida; no se inventa una duración.
- El refresh token de Cognito se guarda en `sessionStorage`; falta un BFF con cookies `HttpOnly`.
- DynamoDB está implementado y declarado, pero no se ha validado contra AWS.
- No hay S3, SNS/SQS/SES ni CloudWatch con recursos reales.
- La infraestructura Terraform y SAM está definida, pero no desplegada ni validada contra AWS.
- No hay despliegue real de staging ni producción.
- El estado remoto, los roles OIDC y el lock de proveedores se preparan en IaC, pero no se inicializaron.
