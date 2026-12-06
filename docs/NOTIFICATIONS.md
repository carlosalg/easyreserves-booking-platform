# Notificaciones y Transactional Outbox

## Objetivo

Las notificaciones no se envían dentro de la petición HTTP ni dependen de que
el proveedor responda para confirmar la operación de negocio. La operación y su
registro de Outbox se escriben en la misma transacción. Un procesador separado
lee, reclama, entrega y registra el resultado.

La entrega es **al menos una vez**, no exactamente una vez. Un proveedor puede
aceptar un mensaje y fallar antes de responder; el registro puede reintentarse.
La deduplicación usa un identificador estable y el proveedor debe tolerar
repeticiones.

## Componentes

```text
Servicio de negocio
  -> Transaction.put_notification()
  -> tabla/items de Outbox (misma transacción)

NotificationProcessor
  -> NotificationRepository.list_due()
  -> NotificationRepository.claim()
  -> NotificationProvider.send()
  -> mark_sent / mark_retry / mark_failed

LocalNotificationProvider  -> simula la entrega, sin red
AwsNotificationProvider    -> adaptador SES, deshabilitado por defecto
```

- `backend/app/services/notifications.py`: construye y registra notificaciones.
- `backend/app/services/notification_processor.py`: reclama y procesa lotes.
- `backend/app/services/notification_providers.py`: contrato y proveedores.
- `backend/app/models/notifications.py`: estados y forma del registro.
- `backend/app/cli/notifications.py`: comando local de consulta y proceso.

## Modelo

| Campo | Uso |
|---|---|
| `id` | UUID determinista derivado de `deduplication_key` |
| `reference_type` | `BOOKING` o `EVENT` |
| `reference_id` | ID de la reserva o evento |
| `owner_id` | Usuario destinatario |
| `type` | Tipo estable de notificación |
| `channel` | `EMAIL` |
| `recipient_email` | Correo necesario para entregar; puede ser `null` |
| `payload` | Contenido autocontenido de la entrega |
| `status` | Estado actual |
| `attempts` | Intentos reclamados |
| `max_attempts` | Límite configurable |
| `next_attempt_at` | Próximo intento en UTC |
| `lease_expires_at` | Vencimiento del reclamo de procesamiento |
| `created_at` | Creación |
| `updated_at` | Última transición |
| `sent_at` | Entrega confirmada por el proveedor |
| `last_error` | Último error, sin secretos |
| `deduplication_key` | Clave única de la operación |
| `provider_message_id` | Identificador devuelto por el proveedor |
| `version` | Condición de concurrencia |

El payload no contiene contraseñas, tokens, documentos ni datos de
autenticación. Incluye título, fechas, zona horaria, tiquete y datos necesarios
para construir el mensaje aunque el evento cambie después.

## Estados y transiciones

```text
PENDING -> PROCESSING -> SENT
PENDING -> PROCESSING -> RETRY -> PROCESSING -> SENT
PENDING -> PROCESSING -> RETRY -> PROCESSING -> FAILED
PROCESSING (lease vencido) -> PROCESSING
PENDING/RETRY -> FAILED (sin destinatario o intentos agotados)
SENT, FAILED -> terminales
```

No se crea una notificación antes de que la operación de negocio haya
confirmado sus escrituras. El registro se inserta dentro de la misma unidad de
trabajo; si la operación falla, el rollback elimina también la notificación.

## Deduplicación

La clave se deriva de la transición de negocio:

- `booking.confirmed:<booking_id>`
- `booking.cancelled:<booking_id>`
- `booking.attendance_confirmed:<booking_id>`
- `event.published:<event_id>`

El `id` es un UUID5 determinista de esa clave. SQLite tiene una restricción
`UNIQUE` sobre `deduplication_key`. DynamoDB usa el mismo `id` como clave del
item y la misma clave lógica; una repetición no crea otra fila. El procesador
puede volver a entregar, por lo que la idempotencia del proveedor sigue siendo
necesaria.

## Integración transaccional

| Operación | Notificación | Destinatario |
|---|---|---|
| Crear reserva | `booking.confirmed` | Cliente titular |
| Cancelar reserva (cliente o admin) | `booking.cancelled` | Cliente titular |
| Confirmar asistencia | `booking.attendance_confirmed` | Cliente titular |
| Crear evento | `event.published` | Empresa propietaria |

No se generan notificaciones para gastos, reseñas o favoritos. La creación de
evento se notifica porque es una operación relevante del propietario; no se
envía a participantes que todavía no existen.

Si falta el correo del destinatario, el registro se crea con estado `FAILED`,
`attempts=0` y `last_error` explícito. No se inventa una dirección ni se envía.

## SQLite

- Tabla `notifications`, separada de `records`.
- Índices por `(status, next_attempt_at)`, `(status, lease_expires_at)` y
  `(owner_id, created_at)`.
- `deduplication_key` es `UNIQUE`.
- Inserción con `INSERT OR IGNORE` dentro de la transacción de negocio.
- `claim` usa `BEGIN IMMEDIATE`, lee el registro y actualiza con condición de
  versión.
- `mark_sent`, `mark_retry` y `mark_failed` usan versión y estado
  `PROCESSING`.
- La recuperación incluye `PROCESSING` con `lease_expires_at <= ahora`.
- La tabla se crea con `CREATE TABLE IF NOT EXISTS`; no se borra ni reinicializa
  la base.

## DynamoDB

Se reutiliza la tabla única y los GSIs existentes. No se crean tablas, GSIs ni
recursos.

### Claves

| Entidad | PK | SK |
|---|---|---|
| Notificación | `NOTIFICATION#<id>` | `META` |
| Cola de vencimientos | GSI1 `NOTIFICATIONS` | `DUE#<fecha>#<id>` |
| Notificaciones por dueño | GSI2 `NOTIFICATION_OWNER#<owner_id>` | `<created_at>#<id>` |

- GSI1 se usa como cola ordenada por vencimiento. Los registros `PENDING` y
  `RETRY` usan `next_attempt_at`; los `PROCESSING` usan
  `lease_expires_at`. Los estados terminales no tienen GSI1.
- GSI2 permite consultar por destinatario sin un `Scan`.
- No se requiere un GSI nuevo.
- La operación de negocio inserta el item de notificación en el mismo
  `TransactWriteItems` mediante `DynamoTransaction.put_notification`.
- `claim`, `mark_sent`, `mark_retry` y `mark_failed` usan `PutItem`
  condicionado por `version` y `status`; no hay `Scan` en el procesador.
- Una notificación duplicada bajo la misma clave determinista reemplaza el
  mismo item. La operación de negocio y la idempotencia HTTP reducen esa
  repetición; el procesador mantiene la garantía de al menos una entrega.

## Procesador y reintentos

`NotificationProcessor.process_batch()`:

1. Consulta hasta `NOTIFICATION_BATCH_SIZE` registros vencidos.
2. Reclama cada uno con lease de `NOTIFICATION_PROCESSING_LEASE_SECONDS`.
3. Incrementa `attempts` al reclamar.
4. Llama al proveedor.
5. Marca `SENT`, `RETRY` o `FAILED`.

Backoff:

```text
delay = min(base * 2 ** (attempts - 1), max)
delay = delay * jitter(0.9..1.1)
```

- `NOTIFICATION_RETRY_BASE_SECONDS`: base.
- `NOTIFICATION_RETRY_MAX_SECONDS`: techo.
- `NOTIFICATION_MAX_ATTEMPTS`: límite total.
- `NOTIFICATION_BATCH_SIZE`: lote.
- `NOTIFICATION_PROCESSING_LEASE_SECONDS`: recuperación de huérfanos.

Un error permanente pasa directamente a `FAILED`. Un error temporal o
desconocido se reintenta hasta el límite. Un fallo no detiene el resto del lote.

## Proveedores

### Local

`LocalNotificationProvider` no usa red. Devuelve un identificador
`local:<notification_id>` y el procesador marca `SENT`. El contenido se puede
ver en el Outbox con el comando `list`.

### AWS

`AwsNotificationProvider` es un adaptador SES:

- No importa boto3 hasta construir el cliente.
- No llama a SES si `NOTIFICATION_AWS_ENABLED=false`.
- Usa la cadena estándar de credenciales; no hay claves en el código.
- `NOTIFICATION_AWS_SENDER` y `NOTIFICATION_AWS_REGION` se leen del ambiente.
- Los recursos y permisos de producción no están creados.

Para producción serían necesarios:

- una identidad SES verificada y, si aplica, un dominio verificado;
- permiso IAM `ses:SendEmail` limitado al remitente y a la identidad;
- configuración de región y remitente;
- una decisión de ejecución del procesador (Lambda programada, ECS o worker).
- protección de rebotes/quejas y una política de supresión.

Esos recursos no están en la plantilla actual.

## Consulta local

No se añadieron endpoints HTTP de notificaciones ni un panel administrativo. El
acceso se limita a un comando local para evitar exponer payloads o permitir que
cualquiera ejecute el procesador.

```bash
cd backend
uv run python -m app.cli.notifications list --owner-id <user-id> --limit 20
uv run python -m app.cli.notifications process --limit 20
```

`list` solo muestra metadatos del destinatario indicado; no imprime el payload
completo. `process` ejecuta un único lote, no un daemon ni un cron. No se inicia
automáticamente desde `pnpm dev`.

## Configuración

| Variable | Predeterminado local | Rango |
|---|---:|---|
| `NOTIFICATION_PROVIDER` | `local` | `local`, `aws` |
| `NOTIFICATION_MAX_ATTEMPTS` | 5 | 1–20 |
| `NOTIFICATION_RETRY_BASE_SECONDS` | 30 | 1–3600 |
| `NOTIFICATION_RETRY_MAX_SECONDS` | 3600 | 1–86400 |
| `NOTIFICATION_PROCESSING_LEASE_SECONDS` | 300 | 30–3600 |
| `NOTIFICATION_BATCH_SIZE` | 20 | 1–100 |
| `NOTIFICATION_AWS_ENABLED` | `false` | booleano |
| `NOTIFICATION_AWS_REGION` | vacío | región AWS |
| `NOTIFICATION_AWS_SENDER` | vacío | correo remitente |

`NOTIFICATION_PROVIDER=local` solo se permite con `APP_ENV=local`. Staging y
producción usan `aws`; el adaptador permanece deshabilitado hasta configurar
recursos reales.

## Cobertura de pruebas

`backend/tests/test_notifications.py` cubre:

- inserción de Outbox al reservar;
- rollback de reserva y notificación;
- persistencia SQLite tras reinicio;
- recuperación de `PROCESSING` abandonado;
- dos reclamos simultáneos;
- entrega exitosa;
- error temporal y reintento;
- error permanente;
- agotamiento de intentos;
- backoff y límite;
- deduplicación;
- notificaciones de reserva, cancelación y asistencia;
- destinatario ausente;
- aislamiento por `owner_id`;
- condición DynamoDB por versión/estado;
- operación de Outbox en la transacción DynamoDB.

Estos casos forman parte de la suite del backend en local. El proveedor AWS no está validado.

## Limitaciones

- La entrega es al menos una vez; no se garantiza exactamente una vez.
- No hay worker continuo, cron ni Lambda programada.
- No hay endpoints de notificaciones ni panel administrativo.
- El proveedor AWS no está habilitado ni se probó.
- El procesador local no se ejecuta automáticamente.
- La consulta local requiere conocer el `owner_id`.
- No hay política de rebotes, quejas o supresión de correo.
- No se validó en ejecución.
