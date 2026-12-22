# Observabilidad, métricas y salud

## Alcance

La observabilidad complementa la autenticación, persistencia, concurrencia,
idempotencia, ciclo de vida, fechas y Outbox. No reemplaza ninguno de esos
sistemas ni introduce un almacenamiento de logs propio.

En local todo funciona en memoria y sin red. Staging y producción quedan
preparados para CloudWatch, pero **no se desplegó nada** y las integraciones AWS
están deshabilitadas por defecto.

## Correlation ID

Cada solicitud HTTP recibe un identificador de correlación:

- se genera un UUID hexadecimal de 32 caracteres;
- se acepta `X-Correlation-ID` externo solo si cumple
  `[A-Za-z0-9._:-]{8,128}`;
- un valor inválido se descarta y se genera uno nuevo;
- se guarda en un `ContextVar` por tarea;
- se devuelve en `X-Correlation-ID`;
- se incluye en los logs de esa solicitud.

El identificador no se usa para autenticar ni autorizar. Tampoco se usa como
dimensión de métricas. Los identificadores de reserva, evento y notificación
pueden aparecer en logs de operación, nunca en dimensiones de CloudWatch.

## Logging

`app/core/logging.py` configura el logger raíz una vez:

- Local: formato de texto legible, por defecto `INFO`.
- Staging/producción: JSON a stdout, compatible con CloudWatch Logs.

Campos estructurados:

- `timestamp`
- `level`
- `message`
- `correlation_id`
- `service`
- `environment`
- `module`
- `operation`
- `duration_ms`
- `error_type`
- `booking_id`, `event_id` o `notification_id` cuando aplica
- `method`, `route`, `status_code` en solicitudes HTTP

La ruta se registra como plantilla normalizada, no como URL con IDs o query
string. No se registran cuerpos de solicitud.

### Redacción y privacidad

No se registran:

- contraseñas;
- JWT, refresh tokens ni cookies;
- credenciales o cabeceras `Authorization`;
- payloads completos;
- correos o documentos en logs;
- datos personales en etiquetas de métricas.

Los mensajes de negocio incluyen IDs técnicos, no datos del titular. El
formateador solo publica los campos permitidos; un campo adicional como
`token` no se serializa.

## Manejo centralizado de errores

`ObservabilityMiddleware`:

- crea el contexto de correlación;
- mide la solicitud;
- agrega la cabecera de correlación incluso en errores;
- registra errores inesperados con stack trace solo en el servidor;
- devuelve un `500` genérico sin stack trace;
- registra `4xx` como warning y `5xx` como error;
- no registra el cuerpo ni las credenciales.

Los manejadores de persistencia conservan sus códigos existentes:

- conflicto de persistencia: `409`;
- persistencia ocupada: `503`;
- error de persistencia: `500`.

Los errores HTTP esperados conservan sus contratos. La única adición visible es
la cabecera `X-Correlation-ID`.

## Métricas

Contrato en `app/core/metrics.py`:

```python
metrics.increment(name, value=1, labels={...})
metrics.observe(name, duration_ms, labels={...})
metrics.gauge(name, value, labels={...})
```

### Proveedores

- `LocalMetricsProvider`: contadores, duraciones y gauges en memoria.
- `NoopMetricsProvider`: cuando `METRICS_ENABLED=false`.
- `CloudWatchMetricsProvider`: adaptador preparado; no llama a AWS si
  `CLOUDWATCH_ENABLED=false`.

Un fallo del proveedor de métricas se captura y nunca interrumpe la operación de
negocio.

### API

| Métrica | Tipo | Etiquetas |
|---|---|---|
| `api.requests` | contador | `method`, `route`, `status_class` |
| `api.duration_ms` | duración | `method`, `route` |
| `api.errors` | contador | `method`, `route`, `status_class` |

`route` es la plantilla de ruta. `status_class` es `2xx`, `4xx`, `5xx`, etc.

### Negocio

| Métrica | Etiquetas |
|---|---|
| `bookings.created` | `kind` |
| `bookings.cancelled` | `mode` |
| `bookings.capacity_conflict` | — |
| `bookings.conflict` | `operation` |
| `bookings.attendance_confirmed` | — |
| `events.created` | — |
| `events.conflict` | `operation` |
| `idempotency.replays` | — |
| `idempotency.conflicts` | `reason` |
| `persistence.conflicts` | `operation` |
| `persistence.busy` | `operation` |
| `persistence.errors` | `operation` |

No se incluyen IDs, correos ni correlation IDs en las etiquetas.

### Outbox

El procesador registra:

- `notifications.scanned`
- `notifications.claimed`
- `notifications.sent`
- `notifications.retry`
- `notifications.failed`
- `notifications.skipped`

En SQLite, además, consulta agregados eficientes:

- `notifications.pending`
- `notifications.retry_backlog`
- `notifications.failed_total`
- `notifications.processing_expired`
- `notifications.oldest_pending_age_seconds`

En DynamoDB no se hace `Scan` para calcular estos gauges. El adaptador registra
los contadores del lote y no consulta la tabla completa. Para una alerta exacta
de acumulación en DynamoDB se recomienda añadir una métrica de cola calculada
por el worker o un índice/contador específico.

## Health checks

| Ruta | Uso |
|---|---|
| `/health` | Compatibilidad existente; estado básico |
| `/health/live` | Liveness; no consulta dependencias |
| `/health/ready` | Readiness; consulta persistencia con timeout |

`/health/ready`:

- no escribe;
- usa `asyncio.to_thread` y un timeout configurable;
- devuelve `200` con `persistence: ok` o `503` con
  `persistence: unavailable`;
- no devuelve rutas, motores, credenciales ni excepciones;
- no depende del proveedor de notificaciones, que es opcional.

SQLite usa `SELECT 1`. DynamoDB usa `DescribeTable`; no usa `Scan` ni escribe.

## Alertas propuestas

Los valores son iniciales y deben ajustarse con tráfico real. No se generan
alarmas por un error individual.

| Alerta | Condición | Métrica | Ventana | Severidad | Acción |
|---|---|---|---|---|---|
| Errores 5xx | tasa > 5 % | `api.requests` con `5xx` | 5 min | Alta | Revisar logs correlacionados y readiness |
| Latencia alta | p95 > 1500 ms | `api.duration_ms` | 10 min | Media | Revisar operación y persistencia |
| Operaciones críticas | > 5 errores | `bookings.conflict` + `persistence.errors` | 10 min | Alta | Revisar conflicto, cupo o base |
| Outbox acumulado | pendientes > 100 | `notifications.pending` | 10 min | Alta | Ejecutar/revisar procesador |
| Outbox antiguo | edad > 900 s | `notifications.oldest_pending_age_seconds` | 10 min | Alta | Revisar worker y proveedor |
| Fallos de entrega | > 10 fallos | `notifications.failed` | 15 min | Alta | Revisar SES, destinatarios y reintentos |
| Lease vencido | > 0 durante 5 min | `notifications.processing_expired` | 5 min | Media | Revisar workers y leases |
| Readiness | 3 fallos consecutivos | chequeo `/health/ready` | 3 min | Alta | Revisar persistencia |
| Persistencia ocupada | > 3 eventos | `persistence.busy` | 10 min | Media | Revisar contención SQLite/DynamoDB |

## CloudWatch

### Logs

En Lambda, stdout ya se envía a CloudWatch Logs. El formato JSON de
staging/producción incluye `correlation_id`, `service`, `environment` y
`operation`, lo que permite filtrar por una solicitud.

Recursos/permisos necesarios para producción, no creados:

- log group con retención explícita (por ejemplo, 30 días en staging y 90 en
  producción);
- permiso de Lambda para `logs:CreateLogStream` y `logs:PutLogEvents`;
- filtros métricos o consultas guardadas para `http_request_unhandled`,
  `health_ready_failed` y `notification_failed`.

No se guardan logs en SQLite.

### Métricas

`CloudWatchMetricsProvider` está preparado para `PutMetricData` con namespace
`EasyReserves` y dimensión de ambiente. No se ejecuta si
`CLOUDWATCH_ENABLED=false`.

Permisos necesarios, no creados:

- `cloudwatch:PutMetricData` limitado al namespace;
- región configurada;
- namespace y nombres consistentes por ambiente.

### Alarmas

Las definiciones de la tabla anterior están documentadas, no desplegadas. Para
llevarlas a IaC se necesitarían recursos `AWS::CloudWatch::Alarm` y, si se usan
filtros de logs, `AWS::Logs::MetricFilter`. No están en la plantilla actual.

## Configuración

| Variable | Local | Staging/producción |
|---|---|---|
| `LOG_LEVEL` | `INFO` | `INFO` |
| `LOG_FORMAT` | `text` | `json` |
| `METRICS_PROVIDER` | `local` | `cloudwatch` |
| `METRICS_ENABLED` | `true` | `true` |
| `HEALTH_CHECK_ENABLED` | `true` | `true` |
| `HEALTH_CHECK_TIMEOUT_SECONDS` | `2` | `2` |
| `CLOUDWATCH_ENABLED` | `false` | `false` hasta habilitar recursos |
| `CLOUDWATCH_NAMESPACE` | `EasyReserves` | `EasyReserves` |
| `SERVICE_NAME` | `easyreserves-api` | `easyreserves-api` |

`METRICS_PROVIDER=local` y `CLOUDWATCH_ENABLED=true` se rechazan en local.
`METRICS_PROVIDER=local` se rechaza fuera de local.

## Frontend

`ApiError` conserva `correlationId` leído de `X-Correlation-ID`. No se muestra
automáticamente para no añadir ruido visual ni cambiar los mensajes actuales.
Queda disponible para una futura pantalla de reporte o para copiar el código en
soporte.

CORS expone `X-Correlation-ID`.

## Cobertura de pruebas

`backend/tests/test_observability.py` cubre:

- generación, propagación, validación y aislamiento de correlation IDs;
- cabecera en respuestas exitosas y errores;
- formato JSON y contexto de logging;
- ausencia de campos extra sensibles;
- contadores, duraciones y gauges;
- fallo del proveedor de métricas sin romper la operación;
- eliminación de etiquetas de alta cardinalidad;
- métricas de API, negocio y Outbox;
- liveness y readiness;
- persistencia no disponible sin filtrar detalles;
- error no controlado con correlación y sin stack trace en la respuesta.

Estos casos forman parte de la suite del backend en local. CloudWatch real no está validado.

## Limitaciones

- No se desplegó ni validó en producción.
- CloudWatch está preparado pero deshabilitado; no se crearon alarmas ni log
  groups.
- Las métricas locales viven en memoria y se pierden al reiniciar.
- DynamoDB no calcula gauges exactos del Outbox para evitar `Scan`.
- No hay panel de observabilidad ni endpoint para consultar métricas o logs.
- No hay trazas distribuidas; el correlation ID cubre la solicitud y sus logs,
  no la propagación a un worker asíncrono.
- Los umbrales de alerta son propuestas iniciales.
- No se validó la concurrencia de correlation IDs con un servidor ASGI real.
