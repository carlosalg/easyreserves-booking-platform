# Estado actual

EasyReserves es un prototipo local conectado de extremo a extremo. El frontend React consume la API FastAPI y, en desarrollo, funciona con identidades locales y SQLite. La infraestructura AWS está definida en código, pero no hay recursos desplegados.

## Funcionalidad disponible

- Frontend React 19 + Vite 6 + TypeScript con rutas públicas, panel de cliente y mesa de empresa.
- Registro e inicio de sesión local para desarrollo con roles `CLIENT`, `COMPANY` y `ADMIN`.
- Autenticación Cognito con Authorization Code + PKCE, access token para autorización, ID token solo para atributos de identidad, `state` y `nonce`.
- Integración de Google a través de Cognito preparada en SAM, condicionada a credenciales de Google Cloud.
- Reservas con modalidad, descuento, control de cupo y transacciones; cancelación, asistencia y ledger.
- Idempotencia HTTP en operaciones críticas.
- Persistencia local SQLite y adaptador DynamoDB con contratos equivalentes.
- Outbox transaccional con proveedor local; adaptador SES preparado y deshabilitado.
- Correlation ID, logs estructurados, métricas locales y health checks.
- SAM para la aplicación; Terraform para estado remoto y OIDC de GitHub.
- CI con backend, frontend, Terraform, SAM y E2E local; despliegue manual deshabilitado por defecto.

## Preparado para ambientes reales

- **Cognito:** User Pool, App Client, dominio, grupos y autorizador JWT declarados en SAM. No desplegado.
- **Google:** proveedor `AWS::Cognito::UserPoolIdentityProvider` y App Client específico, activados solo con `GoogleClientId`/`GoogleClientSecret`.
- **DynamoDB:** tabla única, GSIs, transacciones y permisos IAM declarados en SAM. No validado contra AWS.
- **Observabilidad:** logs JSON, métricas y adaptador CloudWatch preparados. Sin alarmas ni recursos creados.
- **Despliegue:** workflows y roles OIDC definidos; sin políticas aplicadas ni entornos de GitHub configurados.

## Limitaciones actuales

- No existe un User Pool, tabla DynamoDB ni despliegue AWS real.
- Google no se validó contra Google Cloud. Un usuario nuevo de Google necesita que un operador le asigne `CLIENT`; Google no asigna roles.
- No hay vinculación automática entre una cuenta existente y una identidad Google. Un correo coincidente con otra cuenta se rechaza; la recuperación o vinculación explícita sigue pendiente.
- La sesión mantiene access e ID token en memoria y el refresh token en `sessionStorage`. Un BFF con cookies `HttpOnly` no está implementado; el riesgo residual es XSS.
- Cada pestaña mantiene su propia sesión y el logout no se propaga entre pestañas. No hay timeout por inactividad adicional al refresh token de Cognito.
- El adaptador DynamoDB y la migración de bloqueos históricos no se han validado con datos reales.
- No hay pagos, reembolsos, conciliación, carga de imágenes, S3, SNS, SQS, SES operativo, Waitlist, panel administrativo, edición de eventos ni servicios de hospedaje y transporte.
- La suite E2E cubre solo la autenticación local; no hay una suite general adaptada al contrato actual.

## Entornos

| Dimensión | Local | Staging | Producción |
|---|---|---|---|
| Autenticación | Proveedor local | Cognito | Cognito |
| Persistencia | SQLite | DynamoDB | DynamoDB |
| Google | No aplica | Opcional vía Cognito | Opcional vía Cognito |
| AWS | No se usa | Preparado, no desplegado | Preparado, no desplegado |

Las instrucciones de configuración están en [ENVIRONMENTS.md](ENVIRONMENTS.md). La autenticación y los roles están en [AUTH.md](AUTH.md); la persistencia, en [PERSISTENCE.md](PERSISTENCE.md).

## Verificación

La suite automatizada se ejecuta con `uv run pytest` en `backend/`, las comprobaciones de TypeScript con `pnpm --dir frontend typecheck` y los flujos E2E locales con las instrucciones de [FRONTEND.md](FRONTEND.md). Los resultados deben obtenerse en el entorno de desarrollo; no se presentan como validación de AWS, Cognito o Google Cloud.
