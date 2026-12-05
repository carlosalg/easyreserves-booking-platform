# Arquitectura

Este documento distingue la arquitectura que existe hoy de la que se propone para producción. La plantilla SAM incluida no despliega todavía Cognito, DynamoDB, S3, SNS ni CloudWatch.

## Arquitectura actual

```text
Navegador
  └── React + Vite + TypeScript
      ├── sesión local (solo la cuenta)
      └── fetch al cliente HTTP centralizado
          └── FastAPI local (uvicorn)
              └── repositorios en memoria
                  └── se pierde todo al reiniciar

AWS SAM (sin desplegar)
  └── API Gateway HTTP API
      └── Lambda Python 3.11
          └── Mangum -> app.main.handler
```

El frontend consume la API real para usuarios, eventos, reservas, cancelaciones, tiquetes, perfiles, paneles, asistencia, recomendaciones, reseñas, favoritos y finanzas. Las reglas de cupo, descuento y transición de estados viven en el backend; el navegador solo previsualiza el precio y muestra los errores del servidor.

La sesión se identifica por el ID de la cuenta y se guarda en `localStorage`. No es autenticación. No hay contraseña, token ni autorización. Los datos de negocio no se guardan en el navegador y se pierden al reiniciar el backend.

La API permite CORS para Vite en desarrollo (`5173`) y preview (`4173`). La lista se controla con `FRONTEND_ORIGINS`.

La plantilla SAM declara una HTTP API y una función Lambda con `CodeUri: ../backend/`, `Handler: app.main.handler`, 256 MB y 15 segundos de timeout. No declara tablas, buckets, user pools, permisos IAM específicos, CORS ni etapas.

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
- GitHub Actions: validación de backend, build del frontend y flujos E2E; despliegue con OIDC en una fase posterior.
- CloudFront + S3: frontend estático con fallback SPA a `index.html`.

Nada de esto está desplegado. La secuencia de implementación está en [ROADMAP.md](../docs/ROADMAP.md).

## Decisiones de diseño propuestas

### DynamoDB

La tabla debe diseñarse desde los patrones de acceso, no como una copia de un modelo relacional. Propuesta de tabla única `EasyReserves` con `PK` y `SK`. **DynamoDB es la persistencia objetivo; no se propone PostgreSQL** sin una decisión arquitectónica explícita:

| Entidad | PK | SK | Índice |
|---|---|---|---|
| Usuario | `USER#<id>` | `PROFILE` | — |
| Correo único | `EMAIL#<correo>` | `USER` | — |
| Evento | `EVENT#<id>` | `META` | — |
| Eventos por empresa | `COMPANY#<id>` | `EVENT#<inicio>#<eventId>` | GSI1 |
| Reserva | `BOOKING#<id>` | `META` | — |
| Reserva por tiquete | `TICKET#<codigo>` | `BOOKING#<id>` | — |
| Reservas por cliente | `CUSTOMER#<id>` | `BOOKING#<creado>#<id>` | GSI1 |
| Reservas por evento | `EVENT#<id>` | `BOOKING#<creado>#<id>` | GSI2 |
| Movimiento contable | `COMPANY#<id>` | `LEDGER#<creado>#<id>` | GSI1 |
| Movimiento por evento | `EVENT#<id>` | `LEDGER#<creado>#<id>` | GSI2 |
| Idempotencia | `IDEMPOTENCY#<clave>` | `META` | TTL |
| Vinculación | `EVENT#<id>` | `COLLAB#<empresa>#<tipo>` | GSI2 |
| Alojamiento | `COMPANY#<id>` | `LODGING#<id>` | — |
| Vehículo | `COMPANY#<id>` | `VEHICLE#<id>` | — |
| Solicitud de servicio | `SERVICE#<id>` | `META` | GSI1/GSI2 |

Accesos principales:

- Eventos publicados por fecha: GSI2 con `PUBLISHED#<año-mes>` y orden por fecha. Los filtros de ciudad y categoría se aplican sobre el resultado o se resuelven con un índice adicional si el volumen lo exige.
- Reservas de un cliente: GSI1 con `CUSTOMER#<id>`.
- Reservas de un evento: GSI2 con `EVENT#<id>`.
- Movimientos de una empresa: GSI1 con `COMPANY#<id>`.

### Cupos y concurrencia

La reserva no puede depender de leer, validar y escribir en pasos separados. Propuesta:

1. `UpdateItem` sobre el evento con `ConditionExpression: reserved + :cantidad <= capacity`.
2. `TransactWriteItems` que incluya la actualización del evento, la reserva y el movimiento contable.
3. Clave de idempotencia con `PutItem` condicional y TTL para rechazar reintentos.
4. Cancelación transaccional: cambiar la reserva solo si está `CONFIRMED`, devolver el cupo solo si `reserved >= cantidad` y registrar el reverso.

La máquina de estados de la reserva debe definir qué transiciones son válidas. Una reserva confirmada no es lo mismo que un pago recibido.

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

- User Pool con grupos `CLIENT`, `COMPANY` y `ADMIN`.
- App client para SPA sin secreto.
- Autorizador JWT en API Gateway.
- La Lambda obtiene el usuario del token, no del cuerpo de la petición.
- `company_id` y permisos se validan contra el recurso que se quiere modificar.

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
- La plantilla SAM es la vía de infraestructura de esta rama. Los archivos `iac/main.tf`, `.github/workflows/iac.yml` y `.github/workflows/app-deploy.yml` del remoto se conservan y se completarán en una tarea aparte; no se eliminan ni se presentan como funcionales.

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
7. Frontend conectado a la API. **Completado en este prototipo**, con la limitación de sesión por ID.
8. Despliegue controlado con SAM, GitHub Actions y OIDC.

Cada paso debe mantener la aplicación funcionando y tener pruebas antes de avanzar.
