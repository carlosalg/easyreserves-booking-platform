# EasyReserves

EasyReserves es una aplicación web para descubrir eventos, reservar cupos y gestionar la operación de empresas que organizan experiencias. El frontend está construido con React, Vite y TypeScript; la API está hecha con FastAPI y persiste en SQLite en local y DynamoDB en AWS.

**Estado:** prototipo local conectado de extremo a extremo. El frontend consume la API real y funciona con identidades locales sin Cognito. La autenticación con Cognito, el adaptador DynamoDB, las reservas transaccionales y la idempotencia HTTP están implementados en código, pero requieren validar recursos reales; no hay despliegue en AWS ni pagos. En local los datos persisten en SQLite y las reservas usan transacciones entre procesos.

## Qué resuelve

Un cliente necesita encontrar un plan, saber si quedan cupos, reservar y conservar un comprobante. Una empresa necesita publicar eventos, controlar la ocupación, confirmar asistentes y revisar sus movimientos. EasyReserves reúne las dos experiencias en una sola aplicación con una identidad visual común.

La cartelera pública es editorial y visual. La mesa de operación de la empresa es más densa y funcional. La dirección de diseño está documentada en [DESIGN.md](DESIGN.md) y el producto en [PRODUCT.md](PRODUCT.md).

## Funcionalidades

### Cliente

- Autenticación con Amazon Cognito preparada con OAuth PKCE; el backend valida el token y deriva la identidad.
- Exploración de eventos publicados con búsqueda, filtros por ciudad, categoría y fechas, y orden por fecha o precio.
- Ficha de evento con cartel, información práctica, empresa organizadora y reseñas.
- Reserva con modalidad Individual, Pareja, Familiar o Escolar, con sus descuentos y validaciones del servidor.
- Tiquete con código, titular, cantidad, modalidad, estado y opción de impresión.
- Panel con próxima experiencia, reservas, cancelación, favoritos, recomendaciones y perfil.
- Perfil editable y perfil público con actividad opcional.
- Reseñas después de que la empresa confirma la asistencia.

### Empresa

- Perfil público de la empresa; el alta y el rol se gestionan en Cognito cuando el User Pool está configurado.
- Publicación de eventos con fecha, lugar, precio, cupo, descripción e imagen por URL.
- Panel de operación con próximo evento, ocupación, reservas activas, asistentes y ventas registradas.
- Listado de reservas por evento y confirmación de asistencia.
- Exportación de reservas a CSV.
- Finanzas por evento: ventas registradas, cancelaciones, gastos y resultado operativo.
- Registro de gastos.

### API

La API expone usuarios, eventos, reservas, empresas, perfiles, recomendaciones, reseñas y favoritos. Está centralizada en `frontend/src/lib/api.ts`; ningún componente hace `fetch` directamente. Los contratos están tipados en `frontend/src/lib/types.ts`.

## Tecnologías

- **Frontend:** React 19, Vite 6, TypeScript, React Router, TanStack Query, Lucide y CSS propio con tokens.
- **Dependencias del frontend:** `pnpm` con `pnpm-lock.yaml` en `frontend/` y `frontend/tests/`.
- **Backend:** Python 3.11, FastAPI, Pydantic v2, Mangum para Lambda y PyJWT para validar tokens de Cognito.
- **Dependencias del backend:** `uv` con `pyproject.toml` y `uv.lock`. `uv.lock` es la única fuente de versiones Python.
- **Identidad:** Amazon Cognito User Pools, grupos `CLIENT`, `COMPANY` y `ADMIN`.
- **Pruebas:** `pytest`, comprobación de TypeScript y flujos E2E con Playwright.
- **Infraestructura:** AWS SAM con User Pool, App Client, grupos y autorizador declarados. La plantilla no se despliega desde el repositorio.

## Estructura

```text
EasyReserves/
├── backend/
│   ├── app/
│   │   ├── api/routes/      endpoints HTTP
│   │   ├── core/            configuración, CORS y fechas
│   │   ├── models/          modelos de notificaciones
│   │   ├── repositories/    contratos, SQLite y DynamoDB
│   │   ├── schemas/         validación de entrada
│   │   ├── services/        reglas de negocio
│   │   └── main.py          aplicación y handler Lambda
│   ├── tests/
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── components/      sistema visual y componentes compartidos
│   │   ├── hooks/           consultas y mutaciones por dominio
│   │   ├── lib/             API, tipos, formato, validación y filtros
│   │   ├── pages/           rutas públicas y de empresa
│   │   ├── state/           sesión y notificaciones
│   │   └── styles/          tokens y estilos
│   ├── public/posters/      carteles de los datos de demostración
│   ├── tests/               E2E y pruebas unitarias locales
│   ├── pnpm-lock.yaml
│   └── package.json
├── scripts/dev.mjs          orquestador de API y frontend
├── package.json             comando raíz `pnpm dev`
├── docs/
├── infrastructure/
├── iac/                     Terraform: estado y OIDC compartido
├── PRODUCT.md
├── DESIGN.md
└── .github/workflows/       CI, validación y despliegue manual
```

## Requisitos

- Python 3.11 y [uv](https://docs.astral.sh/uv/).
- Node.js 22 o superior. Las pruebas unitarias de `frontend/tests` requieren Node.js 22.6 o superior por `--experimental-strip-types`.
- [pnpm](https://pnpm.io/installation) 11. Se recomienda activarlo con Corepack:
  `corepack enable` y `corepack prepare pnpm@11.4.0 --activate`.
- Un navegador moderno.
- Para desarrollo local no necesitas Cognito. Para staging o producción sí necesitas un User Pool con App Client SPA, dominio Hosted UI y grupos `CLIENT`, `COMPANY` y `ADMIN`.

## Ejecución local

El modo local usa identidades y tokens de desarrollo; no requiere AWS. Instala dependencias y prepara el entorno una sola vez:

```bash
pnpm --dir frontend install
cp frontend/.env.local.example frontend/.env
cp .env.local.example .env
cd backend
uv sync
cd ..
```

No tienes que completar variables de Cognito. El backend es fail-closed: sin `.env` con `APP_ENV=local` y `AUTH_PROVIDER=local` no habilita el proveedor local. El backend genera el secreto de desarrollo en `backend/.local/dev-auth-secret`, ignorado por Git. `pnpm dev` pasa el `.env` de la raíz a Uvicorn; si ejecutas Uvicorn directamente, usa `--env-file ../.env`.

En Windows, `cp` se puede sustituir por `Copy-Item`.

Desde la raíz del repositorio:

```bash
pnpm dev
```

El comando inicia ambos servicios, muestra su salida y los detiene juntos con `Ctrl+C`:

- Frontend: `http://127.0.0.1:5173`
- API: `http://127.0.0.1:8000`
- Documentación de la API: `http://127.0.0.1:8000/docs`

La variable `VITE_API_URL` define la URL de la API; si no se configura, se usa `http://127.0.0.1:8000`. El backend permite por defecto los orígenes `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:4173` y `http://127.0.0.1:4173`. Se pueden cambiar con `FRONTEND_ORIGINS`.

### Autenticación local y Cognito

En local, `/ingresar` muestra un selector con tres identidades definidas en el backend:

- **Cliente:** Valentina Ríos.
- **Empresa:** Casa Nómada Eventos.
- **Administración:** Administración local.

Al elegir una, el backend emite un JWT local firmado con HS256. El frontend lo guarda en `sessionStorage` y lo envía como `Authorization: Bearer`. El backend valida firma, emisor, audiencia, expiración, sujeto y coincidencia de rol. El selector solo existe con `APP_ENV=local` y `AUTH_PROVIDER=local`.

En staging y producción, el frontend usa OAuth Authorization Code + PKCE con Cognito. La API recibe el **access token**, valida firma RS256 con JWKS, emisor, expiración, `token_use=access`, `client_id` y scopes. Para correo y verificación recibe el ID token en `X-Cognito-Id-Token` solo en `POST /auth/profile`; el frontend valida el claim `nonce` y el backend exige `token_use=id`, `aud` y el mismo `sub`. Después carga el perfil local por `auth_subject` y aplica las comprobaciones de rol y propiedad.

El rol de Cognito se toma de `cognito:groups`: `ADMIN` tiene prioridad, luego `COMPANY` y `CLIENT`. Un token sin un grupo reconocido recibe `403`; no se asigna `CLIENT` por defecto. La asignación de grupos se hace manualmente en Cognito.

Google se integra únicamente a través de Cognito: `Google → Cognito → EasyReserves`. SAM declara el IdP y un App Client con `SupportedIdentityProviders: [COGNITO, Google]` cuando se proporcionan `GoogleClientId` y `GoogleClientSecret`; el frontend muestra «Continuar con Google» solo con `VITE_COGNITO_GOOGLE_ENABLED=true`. El backend nunca recibe tokens de Google. Google no asigna roles: un usuario nuevo necesita que un operador le asigne `CLIENT` como cualquier cuenta de Cognito. La configuración funcional está en [docs/AUTH.md](docs/AUTH.md).

El backend falla al arrancar si `AUTH_PROVIDER=local` aparece en staging o producción, o si falta la configuración de Cognito en un ambiente real. Las rutas `/auth/local/*` no se registran fuera de local.

### Persistencia local y DynamoDB

En local los datos se guardan en `backend/.local/easyreserves.sqlite3` y sobreviven a los reinicios. El seed es idempotente y no duplica usuarios, eventos ni reservas. No se necesita AWS.

`PERSISTENCE_PROVIDER` selecciona `sqlite` en local o `dynamodb` en staging/producción. SQLite no se acepta fuera de local. DynamoDB está declarado en SAM con una tabla única, tres GSIs, cifrado, PITR y permisos mínimos; no se desplegó. El diseño de claves y la alternativa de DynamoDB Local están en [docs/PERSISTENCE.md](docs/PERSISTENCE.md).

### Reservas concurrentes

La reserva es una unidad atómica: actualización de cupo, reserva, tiquete, movimiento de ledger y auditoría se confirman juntas o se revierten juntas.

- SQLite usa `BEGIN IMMEDIATE`, WAL y `busy_timeout` para serializar escritores entre procesos.
- DynamoDB usa `TransactWriteItems` con condiciones de versión, estado y cupo.
- Los eventos, reservas y usuarios tienen `version`; una escritura con versión desactualizada falla con `409`.
- Una cancelación repetida no libera cupo otra vez; una reserva ya cancelada devuelve `404`.
- Una operación que encuentra contención recuperable devuelve `503` para que el cliente reintente.

La transacción de DynamoDB usa `ClientRequestToken` para reintentos internos y la clave HTTP para reintentos del cliente. Las reglas actuales permiten más de una reserva del mismo cliente para un evento si se usan claves distintas; no se impuso unicidad que el producto no tenía.

### Idempotencia

Las operaciones críticas exigen `Idempotency-Key`:

- `POST /events`
- `POST /events/{event_id}/bookings`
- `POST /bookings/{booking_id}/cancel`
- `POST /admin/bookings/{booking_id}/cancel`
- `POST /companies/{company_id}/bookings/{booking_id}/attendance`
- `POST /companies/{company_id}/events/{event_id}/expenses`

La clave se aísla por usuario y operación, tiene entre 8 y 128 caracteres y se
conserva durante 24 horas (`IDEMPOTENCY_TTL_HOURS`). La repetición con el mismo
contenido devuelve el resultado anterior; un contenido distinto devuelve `409`.
SQLite y DynamoDB guardan la clave en la misma transacción que la operación de
negocio. El frontend genera un UUID por acción y lo reutiliza en sus reintentos.
El detalle está en [docs/IDEMPOTENCY.md](docs/IDEMPOTENCY.md).

### Ciclo de vida y cancelaciones

- Una reserva `CONFIRMED` puede cancelarla su titular hasta 24 horas antes del evento (`CANCELLATION_CUTOFF_HOURS`).
- No se puede cancelar una reserva `CANCELLED`, una `COMPLETED` ni una vez iniciado el evento.
- La asistencia se habilita 2 horas antes del inicio (`ATTENDANCE_OPEN_MINUTES_BEFORE`) y se cierra en `ends_at`.
- Una reserva `CANCELLED` no se puede marcar como asistida ni vuelve a liberar cupo.
- El administrador puede cancelar una reserva `CONFIRMED` fuera de plazo con `POST /admin/bookings/{id}/cancel`, motivo obligatorio, idempotencia y auditoría.
- El cliente puede incluir un motivo opcional al cancelar.
- `is_finished` se deriva de `ends_at`; el estado `FINISHED` no se persiste.
- El detalle está en [docs/LIFECYCLE.md](docs/LIFECYCLE.md).
- Los eventos nuevos guardan `starts_at`, `ends_at` y `timezone`. Los antiguos conservan su inicio y muestran la finalización como no definida.

### Notificaciones y Outbox

- La confirmación de reserva, la cancelación, la asistencia y la creación de evento generan registros de notificación en la misma transacción que la operación.
- Si la operación falla, el registro también se revierte.
- Un procesador independiente reclama y entrega; la petición HTTP no envía correos.
- La entrega es al menos una vez. La deduplicación usa una clave estable y el identificador del proveedor.
- En local se usa `LocalNotificationProvider`, sin red ni correo real.
- El proveedor SES está preparado pero deshabilitado por defecto; no se crearon recursos AWS.
- El detalle y los comandos están en [docs/NOTIFICATIONS.md](docs/NOTIFICATIONS.md).

```bash
cd backend
uv run python -m app.cli.notifications list --owner-id <user-id>
uv run python -m app.cli.notifications process --limit 20
```

### Observabilidad

- Cada solicitud recibe `X-Correlation-ID` y lo conserva en logs y errores.
- Los logs locales son legibles; staging/producción usan JSON compatible con CloudWatch Logs.
- Hay métricas de API, negocio y Outbox con proveedor local y adaptador CloudWatch deshabilitado.
- `/health/live` no consulta dependencias; `/health/ready` comprueba persistencia con timeout.
- El detalle y las alertas propuestas están en [docs/OBSERVABILITY.md](docs/OBSERVABILITY.md).

### Infraestructura como código

- **AWS SAM** es el propietario de Cognito, API Gateway, Lambda, DynamoDB, log group e IAM de ejecución.
- **Terraform** administra solo la base compartida: bucket/tabla de estado y OIDC de GitHub.
- No hay recursos duplicados entre ambas herramientas.
- Local no usa AWS; staging y producción tienen stacks y roles separados.
- El estado remoto no está inicializado; los roles OIDC existen solo en código y no tienen políticas.
- La configuración de Terraform está definida y tiene lockfiles; no se desplegó ni validó contra AWS.
- Detalle en [docs/INFRASTRUCTURE.md](docs/INFRASTRUCTURE.md), [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) y [docs/COSTS.md](docs/COSTS.md).

### CI/CD

- `.github/workflows/ci.yml`: backend, frontend, Terraform, SAM, dependency review y E2E local.
- `.github/workflows/app-deploy.yml`: solo manual; `deploy=false` por defecto; OIDC por environment.
- Sin access keys, sin `apply` y sin despliegues automáticos.
- Production requiere un GitHub Environment con aprobación manual.
- Detalle en [docs/CI_CD.md](docs/CI_CD.md) y [docs/GITHUB_SETUP.md](docs/GITHUB_SETUP.md).

## Pruebas

Backend:

```bash
cd backend
uv run pytest
```

Frontend: comprobación de tipos y build:

```bash
pnpm --dir frontend typecheck
pnpm --dir frontend build
```

Flujos E2E (requieren API y frontend en marcha):

```bash
pnpm --dir frontend/tests install
pnpm --dir frontend/tests exec playwright install chromium
APP_URL=http://127.0.0.1:5173 API_URL=http://127.0.0.1:8000 pnpm --dir frontend/tests test
```

La prueba E2E `test` ejecuta el flujo de autenticación local. La suite de backend cubre autenticación, configuración de ambientes, persistencia SQLite/DynamoDB, concurrencia, rollback, versiones, duplicados, idempotencia HTTP, ciclo de vida de reservas, modelo temporal de eventos, Outbox de notificaciones y observabilidad, con SQLite en memoria y dobles de DynamoDB/Cognito. No hay una suite E2E general adaptada al contrato actual.

## Variables de entorno

Archivos de ejemplo:

- `.env.local.example` / `frontend/.env.local.example`: desarrollo sin Cognito.
- `.env.staging.example` / `frontend/.env.staging.example`: Cognito de staging.
- `.env.production.example` / `frontend/.env.production.example`: Cognito de producción.
- `.env.example` / `frontend/.env.example`: plantilla local compatible.

El backend usa `APP_ENV`, `AUTH_PROVIDER`, `PERSISTENCE_PROVIDER`, `SQLITE_PATH`, `SQLITE_BUSY_TIMEOUT_MS`, `IDEMPOTENCY_TTL_HOURS`, `CANCELLATION_CUTOFF_HOURS`, `ATTENDANCE_OPEN_MINUTES_BEFORE`, `NOTIFICATION_PROVIDER`, `NOTIFICATION_MAX_ATTEMPTS`, `NOTIFICATION_RETRY_BASE_SECONDS`, `NOTIFICATION_RETRY_MAX_SECONDS`, `NOTIFICATION_PROCESSING_LEASE_SECONDS`, `NOTIFICATION_BATCH_SIZE`, `NOTIFICATION_AWS_ENABLED`, `NOTIFICATION_AWS_REGION`, `NOTIFICATION_AWS_SENDER`, `LOG_LEVEL`, `LOG_FORMAT`, `METRICS_PROVIDER`, `METRICS_ENABLED`, `HEALTH_CHECK_ENABLED`, `HEALTH_CHECK_TIMEOUT_SECONDS`, `CLOUDWATCH_ENABLED`, `CLOUDWATCH_NAMESPACE`, `SERVICE_NAME`, `FRONTEND_ORIGINS`, `COGNITO_REGION`, `COGNITO_USER_POOL_ID`, `COGNITO_APP_CLIENT_ID` y `COGNITO_REQUIRED_SCOPES`. En staging/producción usa `DYNAMODB_TABLE_NAME` y `AWS_REGION`; en local puede generar el secreto automáticamente o recibir `LOCAL_AUTH_SECRET`/`LOCAL_AUTH_SECRET_FILE`.

El frontend usa `VITE_APP_ENV`, `VITE_AUTH_PROVIDER`, `VITE_API_URL` y, solo para Cognito, las variables `VITE_COGNITO_*`.

No hay credenciales reales, client secret ni valores productivos en el repositorio. La separación completa está en [docs/ENVIRONMENTS.md](docs/ENVIRONMENTS.md).

## Limitaciones conocidas

- **Autenticación local sin AWS; producción pendiente de configurar.** En local se usan identidades y JWT firmados por el backend. En staging/producción el código exige Cognito, pero no hay un User Pool desplegado ni valores reales en el repositorio. El refresh token de Cognito se guarda en `sessionStorage`; un BFF con cookies `HttpOnly` queda pendiente.
- **Persistencia local en SQLite; DynamoDB sin desplegar.** En local los datos sobreviven a reinicios. En staging/producción el adaptador DynamoDB está implementado, pero no se validó contra AWS.
- **Imágenes por URL.** No hay carga de archivos ni almacenamiento S3. Las imágenes de demostración son SVG locales.
- **Sin pagos.** Una reserva nace confirmada; no existe cobro, reembolso ni conciliación. Las ventas se muestran como pendientes de cobro.
- **Clave de idempotencia en memoria.** Si se recarga el navegador, el cliente pierde la clave de la acción y un reintento manual se considera una acción nueva. No se guarda en `localStorage`.
- **Eventos antiguos sin `ends_at`.** Conservan su inicio real y muestran la finalización como no definida; no se inventa una duración. La asistencia no se cierra automáticamente para esos registros hasta que se complete su horario.
- **Notificaciones al menos una vez.** No se garantiza entrega exactamente una vez. No hay worker continuo, cron, panel ni endpoints de notificaciones; el procesamiento local es manual.
- **SES preparado, no habilitado.** No se enviaron correos ni se crearon recursos, permisos o identidades SES.
- **Observabilidad sin desplegar.** CloudWatch está preparado en código y documentación, pero no hay alarmas ni métricas centralizadas creadas. SAM define un log group de Lambda con retención; no se desplegó.
- **Infraestructura preparada, no desplegada.** Terraform y SAM están definidos en código, pero no hay estado remoto inicializado, roles OIDC creados, build de SAM ni stack AWS.
- **CI/CD no ejecutado.** Los workflows están definidos y no se ejecutaron; los roles OIDC aún no tienen políticas y los GitHub Environments no están configurados.
- **Funcionalidades no disponibles.** Hospedaje, transporte, vinculaciones entre empresas, seguimiento entre perfiles, catálogo geográfico remoto, conversión de monedas, edición o despublicación de eventos y administración de empresas no tienen endpoints en esta versión. No se muestran como operativas.
- **Correo y datos privados.** El registro devuelve una vista filtrada y el perfil público no expone documento ni dirección. Aun así, el prototipo no debe usarse con datos personales reales.

El detalle está en [docs/STATUS.md](docs/STATUS.md). Las decisiones de diseño están en [DESIGN.md](DESIGN.md).

## Arquitectura

El repositorio separa frontend React, API FastAPI, persistencia SQLite/DynamoDB e infraestructura. La dirección serverless usa API Gateway, Lambda, DynamoDB, Cognito, AWS SAM y OIDC de GitHub; no se propone PostgreSQL sin una decisión arquitectónica explícita. El detalle está en [infrastructure/ARCHITECTURE.md](infrastructure/ARCHITECTURE.md), [docs/PERSISTENCE.md](docs/PERSISTENCE.md) y [docs/ROADMAP.md](docs/ROADMAP.md).

## Documentación

- [Producto](PRODUCT.md)
- [Diseño](DESIGN.md)
- [Estado del proyecto](docs/STATUS.md)
- [Autenticación y autorización](docs/AUTH.md)
- [Persistencia y repositorios](docs/PERSISTENCE.md)
- [Idempotencia](docs/IDEMPOTENCY.md)
- [Ciclo de vida de las reservas](docs/LIFECYCLE.md)
- [Notificaciones y Outbox](docs/NOTIFICATIONS.md)
- [Observabilidad y alertas](docs/OBSERVABILITY.md)
- [Infraestructura](docs/INFRASTRUCTURE.md)
- [Despliegue](docs/DEPLOYMENT.md)
- [Costos](docs/COSTS.md)
- [CI/CD](docs/CI_CD.md)
- [Configuración de GitHub](docs/GITHUB_SETUP.md)
- [Ambientes de desarrollo, staging y producción](docs/ENVIRONMENTS.md)
- [Trabajo pendiente](docs/ROADMAP.md)
- [Flujo de trabajo con Git](docs/GIT_WORKFLOW.md)
- [Frontend](docs/FRONTEND.md)
- [Backend](backend/README.md)
- [Frontend README](frontend/README.md)
- [Arquitectura actual y objetivo](infrastructure/ARCHITECTURE.md)

## Contribución

La rama principal es `main`. Cada tarea va en una rama propia y se integra mediante Pull Request. No se hace push ni merge sin autorización.

Los mensajes de commit usan Conventional Commits con el nombre real del integrante responsable:

```text
<type>(<scope>): <Contributor Name> - <description in English>
```

Ejemplos:

```text
feat(bookings): Emilson Oviedo - implement booking cancellation flow
fix(backend): Carlos Pérez - correct booking validation
refactor(frontend): Diego López - simplify reservation components
docs(readme): Emilson Oviedo - update setup instructions
```

El tipo se escribe en minúsculas; el tipo, el ámbito y la descripción se escriben en inglés. El nombre se conserva tal como corresponde. La descripción es breve, clara y sin punto final. El commit de integración de la versión base conserva el mensaje `feat: establish the EasyReserves base application`; esta convención aplica a los commits posteriores. El detalle está en [docs/GIT_WORKFLOW.md](docs/GIT_WORKFLOW.md).
