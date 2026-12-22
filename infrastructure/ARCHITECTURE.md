# Arquitectura

Este documento distingue la arquitectura que existe hoy de la que se propone para producción. La plantilla SAM ya declara Cognito y DynamoDB, pero no se despliega ni se ha validado contra AWS. S3, SNS, SQS, SES y CloudWatch siguen pendientes.

## Arquitectura actual

```text
Navegador
  └── React + Vite + TypeScript
      ├── selector local (solo APP_ENV=local) o Cognito Hosted UI
      └── fetch con Bearer token al cliente HTTP centralizado
          └── FastAPI local (uvicorn)
              ├── AUTH_PROVIDER local: JWT HS256
              ├── AUTH_PROVIDER cognito: access token RS256 + grupos; ID token para atributos
              └── repositorios SQLite (local) / DynamoDB (AWS)
                  └── datos locales persisten; AWS no desplegado

AWS SAM (declarado, sin desplegar)
  └── API Gateway HTTP API
      └── Lambda Python 3.11
          └── Mangum -> app.main.handler
```

El frontend consume la API real para usuarios, eventos, reservas, cancelaciones, tiquetes, perfiles, paneles, asistencia, recomendaciones, reseñas, favoritos y finanzas. Las reglas de cupo, descuento y transición de estados viven en el backend; el navegador solo previsualiza el precio y muestra los errores del servidor.

La identidad se deriva de un token validado en el backend. En local es un JWT HS256 emitido para una de tres identidades fijas; el frontend guarda el token en `sessionStorage`. En Cognito se usa OAuth Authorization Code + PKCE con `state` y `nonce`; el access token se envía en `Authorization`, el ID token en `X-Cognito-Id-Token` solo en `POST /auth/profile` para los atributos de identidad y el refresh token queda en `sessionStorage`. `localStorage` no decide identidad ni permisos. Los datos de negocio no se guardan en el navegador: en local persisten en SQLite y en AWS se usa DynamoDB.

La API exige token en las rutas protegidas y comprueba rol y propiedad. En Cognito los grupos `CLIENT`, `COMPANY` y `ADMIN` vienen de `cognito:groups`; un token sin grupo reconocido recibe `403`, no un rol implícito. El proveedor local solo se registra con `APP_ENV=local` y el arranque falla si aparece en staging/producción. La configuración real del User Pool, el App Client y las URLs de callback es manual y no está incluida en el repositorio.

La API permite CORS para Vite en desarrollo (`5173`) y preview (`4173`). La lista se controla con `FRONTEND_ORIGINS`.

La plantilla SAM declara una HTTP API con CORS y autorizador JWT, una función Lambda con `CodeUri: ../backend/`, `Handler: app.main.handler`, 256 MB y 15 segundos de timeout, un User Pool, un App Client SPA base y otro con Google, un IdP Google condicional, un dominio Hosted UI, los grupos `CLIENT`, `COMPANY` y `ADMIN`, una tabla DynamoDB con tres GSIs, cifrado, PITR, log group con retención y permisos IAM de mínimo privilegio. No declara buckets de aplicación, colas, alarmas ni despliegue. El proxy único de FastAPI sigue validando el token en la Lambda; el autorizador de API Gateway queda preparado para una separación futura de rutas.

## Propiedad de IaC

- **SAM:** Cognito, API Gateway, Lambda, DynamoDB de negocio, log group, rol de ejecución y permisos de la aplicación.
- **Terraform:** bucket/tabla de estado, proveedor OIDC de GitHub y roles OIDC por ambiente. No declara recursos de aplicación.
- **Sin propietario todavía:** SES, SQS, EventBridge, alarmas CloudWatch, S3/CloudFront del frontend.
- Un recurso tiene un único dueño; no hay duplicación entre `infrastructure/template.yaml` e `iac/`.
- El estado de Terraform se separa por clave; no se inicializó ni migró.
- Ver [docs/INFRASTRUCTURE.md](../docs/INFRASTRUCTURE.md) y [docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md).

## Arquitectura objetivo

```text
Navegador
  └── CloudFront + S3 (frontend estático)
      └── API Gateway HTTP API
          ├── Autorizador JWT de Cognito
          └── Lambda Python
              ├── DynamoDB
              ├── S3 (imágenes privadas)
              ├── SNS -> SQS (notificaciones desacopladas)
              ├── SES (correo transaccional)
              └── CloudWatch (logs, métricas, alarmas)
```

Servicios complementarios:

- Cognito: identidad, registro, inicio de sesión y grupos.
- S3: imágenes y archivos, con acceso privado y URLs prefirmadas.
- SNS y SQS: avisos de reservas, cancelaciones, lista de espera y solicitudes, con colas y DLQ.
- SES: correo transaccional cuando el canal lo requiera.
- CloudWatch: observabilidad y alarmas.
- GitHub Actions: validación de backend, build del frontend y flujos E2E; despliegue con OIDC cuando se configuren las políticas.
- CloudFront + S3: frontend estático con fallback SPA a `index.html`.

Cognito está declarado en la plantilla y validado en código, pero no hay recursos desplegados ni configuración real. El resto de la arquitectura objetivo sigue pendiente. La secuencia está en [ROADMAP.md](../docs/ROADMAP.md).

## Decisiones de diseño propuestas

### DynamoDB

La tabla debe diseñarse desde los patrones de acceso, no como una copia de un modelo relacional. La implementación actual usa tabla única `easyreserves-<ambiente>` con `pk`, `sk`, `data` y tres GSIs. **DynamoDB es la persistencia objetivo; no se propone PostgreSQL** sin una decisión arquitectónica explícita:

| Entidad | PK | SK | Índice / consulta |
|---|---|---|---|
| Usuario | `USER#<id>` | `PROFILE` | GSI1 `EMAIL#<email>`, GSI2 `AUTH#<subject>`, GSI3 `USERS` |
| Evento | `EVENT#<id>` | `META` | GSI1 `EVENTS` por fecha, GSI2 `COMPANY#<id>` |
| Reserva | `BOOKING#<id>` | `META` | GSI1 cliente, GSI2 empresa, GSI3 evento |
| Movimiento contable | `EVENT#<event_id>` | `LEDGER#<creado>#<id>` | Query por evento |
| Reseña | `EVENT#<event_id>` | `REVIEW#<customer_id>` | Query por evento; única por cliente/evento |
| Favorito | `CUSTOMER#<customer_id>` | `FAVORITE#<event_id>` | Query por cliente; único por evento |
| Auditoría | `AUDIT#<tipo>#<id>` | `AUDIT#<creado>#<id>` | Query por entidad |

Accesos principales:

- Usuario por id: `GetItem`; por correo y sujeto: `GetItem` del bloqueo + `GetItem` del usuario; listado: GSI3. Los GSI de correo y sujeto quedan como consultas secundarias, no como autoridad de identidad.
- Eventos: GSI1 para el listado ordenado por fecha; GSI2 para los de una empresa.
- Reservas: GSI1 por cliente, GSI2 por empresa, GSI3 por evento.
- Movimientos: Query de la partición del evento con prefijo `LEDGER#`.
- Reseñas: Query de la partición del evento con prefijo `REVIEW#`.
- Favoritos: Query de la partición del cliente con prefijo `FAVORITE#`.

No se usan `Scan` en rutas de la API. La tabla declara tres GSIs con proyección `ALL`, cifrado, PITR y `PAY_PER_REQUEST`. El tiquete se guarda dentro de la reserva; no requiere una entidad separada.

La creacion y actualizacion de usuarios escriben el perfil, el bloqueo de correo, el bloqueo de sujeto y la auditoria en la misma transaccion. Los bloqueos usan `attribute_not_exists(pk)` y se mueven si cambia el correo o el subject; una condicion fallida no deja cambios parciales. Los correos se normalizan (strip y minusculas); el subject se conserva exacto.

### Cupos y concurrencia

La reserva no depende de leer, validar y escribir en pasos separados. Implementación actual:

1. **SQLite:** `BEGIN IMMEDIATE`, `busy_timeout`, WAL y rollback. La transacción incluye evento, reserva, tiquete, ledger y auditoría. El bloqueo de escritura de la base cubre varias instancias sobre el mismo archivo.
2. **DynamoDB:** `TransactWriteItems` con `ConditionExpression` sobre versión y `reserved + cantidad <= capacity`. La transacción incluye evento, reserva, bloqueo de tiquete, ledger y auditoría.
3. **Versiones:** eventos, reservas y usuarios guardan `version`; una lectura vieja no puede sobrescribir un cambio.
4. **Cancelación:** cambia la reserva solo si está `CONFIRMED`, libera el cupo solo si `reserved >= cantidad` y registra el reverso. Una segunda cancelación no libera cupo.
5. **Tiquete:** el código tiene una clave única en SQLite y un bloqueo condicional en DynamoDB.
6. **Idempotencia:** `Idempotency-Key` se persiste en la misma transacción que la operación; DynamoDB usa `ClientRequestToken` para reintentos internos y la clave HTTP para reintentos del cliente.

La máquina de estados es `CONFIRMED -> CANCELLED` o `CONFIRMED -> COMPLETED`; los dos últimos son terminales en el modelo actual. Una reserva confirmada no es lo mismo que un pago recibido.

### Idempotencia

Las operaciones críticas exigen `Idempotency-Key`. La clave se aísla por usuario y operación, tiene una huella SHA-256 del contenido y se conserva 24 horas (`IDEMPOTENCY_TTL_HOURS`).

- **SQLite:** tabla `idempotency` con clave primaria `(owner_id, operation, key)`. La fila y la operación de negocio se escriben dentro del mismo `BEGIN IMMEDIATE`; un fallo revierte ambas.
- **DynamoDB:** item `IDEMPOTENCY#<owner_id>` / `<operación>#<clave>` incluido en el mismo `TransactWriteItems`. La condición `attribute_not_exists(pk) OR expires_at <= :now` evita duplicados concurrentes y permite reutilizar la clave vencida. `expires_at` es el atributo TTL de la tabla.
- **Respuestas:** replay `200`, contenido distinto `409`, clave en proceso `409`, ausencia/invalidez `400`, contención recuperable `503`.
- **Cliente:** el UUID se genera por acción lógica y se conserva en los reintentos; no se persiste en `localStorage`.

### Ciclo de vida

- `CONFIRMED` es el único estado activo; `CANCELLED` y `COMPLETED` son terminales.
- El cliente cancela hasta `CANCELLATION_CUTOFF_HOURS` antes del inicio; después del inicio no puede cancelar.
- La asistencia se permite entre `ATTENDANCE_OPEN_MINUTES_BEFORE` antes del inicio y `ends_at`.
- `POST /admin/bookings/{id}/cancel` permite la excepción administrativa sobre una reserva `CONFIRMED`, con motivo, idempotencia y auditoría. No permite cancelar una reserva `COMPLETED`.
- `starts_at` y `ends_at` se guardan en UTC; `timezone` conserva la zona IANA. `is_finished` se deriva de `ends_at`. Los eventos antiguos sin `ends_at` se leen como finalización no definida, sin inventar duración.
- SQLite y DynamoDB mantienen las mismas reglas; la transacción y las condiciones de versión aplican a la cancelación y la asistencia.

### Notificaciones

- Las notificaciones usan Transactional Outbox: la operación de negocio y el registro se escriben en la misma transacción.
- SQLite usa la tabla `notifications`; DynamoDB usa `NOTIFICATION#<id>` en la tabla única.
- Se reutiliza GSI1 como cola de vencimientos (`NOTIFICATIONS`) y GSI2 para notificaciones por dueño. No requiere un GSI adicional.
- El procesador reclama con lease y condición de versión/estado; puede recuperar `PROCESSING` vencidos.
- La entrega es al menos una vez, con backoff y deduplicación. No se promete exactamente una vez.
- El proveedor local no usa red. El adaptador SES está preparado y deshabilitado; no se crearon identidades, permisos ni recursos.
- Para producción harían falta SES, permisos `ses:SendEmail`, una identidad verificada y un worker programado; no se ha desplegado.

### Observabilidad

- `ObservabilityMiddleware` asigna `X-Correlation-ID`, registra solicitudes y evita exponer stack traces.
- Local: logs de texto y métricas en memoria. Staging/producción: JSON y adaptador CloudWatch preparado.
- CloudWatch Logs recibe stdout de Lambda; las alarmas y log groups no están creados.
- `/health/live` no depende de servicios; `/health/ready` comprueba persistencia con timeout y sin escrituras.
- No se envían IDs, correos ni correlation IDs como dimensiones de métricas.
- Permisos futuros: `logs:CreateLogStream`, `logs:PutLogEvents` y `cloudwatch:PutMetricData`; no se añadieron.

### Dinero

- Guardar importes en unidades menores enteras (`price_minor`) con el exponente de la moneda.
- Validar el código ISO 4217.
- Guardar la tasa de cambio usada en la operación como instantánea: valor, fecha, fuente y monedas.
- No recalcular históricos con tasas nuevas.
- Separar pago pendiente, confirmado, rechazado, reembolsado y cancelado.

### Fechas

- Guardar `starts_at` en UTC y `timezone` IANA del evento.
- Guardar también la fecha local si se necesita agrupar por día.
- Aceptar fechas con offset; no interpretar una fecha sin zona como UTC sin una decisión explícita.
- Revalidar al reservar, cancelar y marcar asistencia.

### Cognito

- User Pool con grupos `CLIENT`, `COMPANY` y `ADMIN`. **Declarado en SAM.**
- App client para SPA sin secreto. **Declarado en SAM.**
- Proveedor Google como IdP de Cognito y App Client con `SupportedIdentityProviders: [COGNITO, Google]` cuando hay credenciales. **Declarado en SAM, condicionado; no desplegado.**
- Autorizador JWT en API Gateway. **Declarado en SAM; el proxy único todavía valida en la Lambda.**
- La Lambda obtiene el usuario del **access token**, no del cuerpo de la petición. **Implementado en `app/core/auth.py` y `app/api/deps.py`.**
- Se validan `token_use=access`, `client_id`, scopes y un grupo reconocido; sin grupo se devuelve `403`. **Implementado.**
- `company_id` y permisos se validan contra el recurso que se quiere modificar. **Implementado en rutas y servicios; pendiente de pruebas.**
- El frontend usa OAuth PKCE y guarda el refresh token en `sessionStorage`. **Implementado; pendiente de configurar el User Pool.**
- En local se usa `AUTH_PROVIDER=local` con JWT HS256 y tres identidades fijas; no requiere Cognito. **Implementado.**
- La configuración local, staging y producción se separa por variables de entorno y por el User Pool/App Client usados. **Preparado.**

### S3

- Bucket privado, acceso público bloqueado, cifrado en reposo.
- URLs prefirmadas para subida y lectura.
- Claves por propietario y tipo: `users/<id>/avatar/...`, `events/<id>/cover/...`.
- Validación de tipo, tamaño y propietario antes de firmar.
- Política de retención y borrado.

### SNS, SQS y SES

- Eventos de negocio: reserva confirmada, reserva cancelada, oferta de lista de espera, solicitud de servicio aceptada o rechazada.
- SNS publica; SQS desacopla el procesamiento y sostiene reintentos y DLQ.
- SES envía correo transaccional cuando el canal lo requiera.
- No enviar datos personales innecesarios en el mensaje.
- Idempotencia por evento para no duplicar avisos.

### Lista de espera y panel administrativo

- Waitlist por evento, orden de prioridad y expiración de la oferta de cupo.
- Liberación automática del siguiente cupo cuando una reserva se cancela.
- Panel administrativo separado de la mesa de empresa, con permisos `ADMIN`.
- Auditoría persistente de acciones administrativas.

### CloudWatch

- Logs JSON con `request_id`, ruta, estado, duración y usuario cuando exista.
- Métricas de reservas creadas, conflictos de cupo, errores 4xx/5xx y latencia.
- Alarmas por errores 5xx, throttling y conflictos altos.
- Retención de logs definida.

### CI/CD

- GitHub Actions con OIDC hacia AWS, sin claves estáticas.
- `sam validate` y `sam build` en cada Pull Request.
- Despliegue a un entorno de desarrollo después de aprobar.
- Frontend a S3 y invalidación de CloudFront.
- SAM es la vía de recursos de aplicación. Terraform administra solo la base de estado y OIDC; los roles todavía no tienen políticas de despliegue. `ci.yml` valida estáticamente y no ejecuta `apply`; `app-deploy.yml` es manual y está deshabilitado por defecto. El CD manual está preparado; habilitarlo con políticas y aprobaciones reales queda pendiente.

## Seguridad

- Ninguna regla de autorización debe depender de ocultar botones en el frontend.
- Los identificadores enviados por el cliente no sustituyen al token.
- Los errores no deben exponer detalles internos.
- Los secretos viven en AWS Secrets Manager, SSM o variables del entorno; nunca en el repositorio.
- Los documentos personales no se devuelven en perfiles públicos ni en tiquetes.
- Las imágenes no se sirven desde buckets públicos.

## Ruta de migración

1. Autenticación y autorización.
2. DynamoDB con repositorios y escrituras condicionales.
3. Dinero y fechas consistentes.
4. S3 para imágenes.
5. SNS, SQS, SES y CloudWatch.
6. Lista de espera y panel administrativo.
7. Frontend conectado a la API y autenticación Cognito. **Implementado en código**, pendiente de configurar y validar un User Pool real.
8. Despliegue controlado con SAM, GitHub Actions y OIDC.

Cada paso debe mantener la aplicación funcionando y tener pruebas antes de avanzar.
