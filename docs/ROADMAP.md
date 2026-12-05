# Tareas siguientes

El orden prioriza seguridad, consistencia y persistencia antes de ampliar funcionalidades. Cada tarea debe tener su propia rama, partir de `main` actualizado y cerrarse con un Pull Request.

## Arquitectura objetivo

La dirección acordada es serverless en AWS. Este roadmap no implementa esa arquitectura todavía:

1. API Gateway y AWS Lambda.
2. DynamoDB como base de datos principal.
3. Cognito para identidad y sesiones.
4. Autorización real para clientes, empresas y administradores.
5. Reservas atómicas, concurrencia e idempotencia.
6. Cancelaciones consistentes y disponibilidad.
7. Lista de espera (Waitlist).
8. Panel administrativo.
9. Notificaciones con SNS/SQS y, cuando corresponda, SES.
10. CloudWatch, métricas y alarmas.
11. AWS SAM, GitHub Actions y OIDC.

**No se propone PostgreSQL.** La persistencia objetivo es DynamoDB; cualquier cambio de motor requiere una decisión arquitectónica explícita.

## Fase 0. Base del proyecto

Rama actual: `chore/project-foundation`.

- Estructura de backend por responsabilidades.
- Migración a `uv` con `pyproject.toml` y `uv.lock` como única fuente de dependencias Python.
- Frontend React + Vite + TypeScript con sistema visual propio y pnpm.
- Cliente HTTP centralizado, tipos de contrato, sesión local y notificaciones.
- Portada, cartelera, detalle, reserva, tiquete, panel de cliente y mesa de empresa.
- API ampliada con reservas por cliente y empresa, finanzas, gastos, reseñas y favoritos.
- CORS local, script de datos de demostración y documentación de producto y diseño.
- Ejecución conjunta con `pnpm dev`.
- Workflow de validación con pnpm, uv, TypeScript, build y E2E.

## Fase 1. Identidad y protección de datos

### `feat/authentication`

- Crear el User Pool de Cognito y los grupos `CLIENT`, `COMPANY` y `ADMIN`.
- Validar el token en API Gateway o en la Lambda.
- Exponer `/me` con el usuario autenticado.
- Eliminar `customer_id` y `company_id` de los cuerpos cuando puedan deducirse del token.
- Sustituir la sesión local por el token y retirar la recuperación por ID.
- Añadir pruebas de token ausente, inválido y con rol incorrecto.

Depende de una decisión de producto sobre el registro: si Cognito gestiona el alta o el backend crea el perfil después del registro.

### `fix/auth-idor`

- Comprobar que una empresa solo gestiona sus eventos, reservas y movimientos.
- Comprobar que un cliente solo consulta y cancela sus reservas.
- Proteger el tiquete y el panel de empresa.
- Devolver 403 o 404 según corresponda, sin filtrar la existencia del recurso.

### `fix/ticket-access`

- Exigir autenticación para consultar un tiquete.
- Permitir la consulta al titular, a la empresa organizadora y a administradores.
- Retirar `customer_id` de la URL de cancelación cuando exista token.
- Definir si el código de tiquete se puede validar en la entrada sin sesión.

## Fase 2. Reglas de negocio

### `fix/booking-capacity-atomic`

- Implementar la reserva con escritura condicional o transacción.
- Añadir clave de idempotencia para evitar reservas duplicadas por reintentos.
- Definir la máquina de estados de la reserva.
- Probar solicitudes concurrentes.

### `fix/money-precision`

- Guardar importes en unidades menores o `Decimal`.
- Validar códigos ISO 4217.
- Definir redondeo y conservar la instantánea de la tasa de cambio.
- Separar reserva confirmada de pago recibido.

### `fix/booking-cancellation-rules`

- Definir quién puede cancelar y hasta cuándo.
- Definir qué ocurre con el cupo, el pago y el reembolso.
- Registrar la cancelación como operación con estado y auditoría.
- Reflejarla en el panel de la empresa y en los totales netos.

Requiere decisiones de producto antes de implementar.

### `fix/dashboard-sales-net`

- Distinguir ventas pendientes, confirmadas, canceladas y reembolsadas.
- Calcular ingresos netos y resultado sin contar canceladas.
- Definir si una reserva `COMPLETED` sigue contando como asistente.

### `fix/recommendations-status`

- Ignorar reservas canceladas en el historial.
- Volver a recomendar eventos cuya reserva se canceló.
- Documentar los criterios de afinidad.

### `fix/datetime-aware`

- Definir la zona horaria del evento y guardarla.
- Aceptar y devolver fechas con offset.
- Revalidar fechas al reservar, cancelar y marcar asistencia.
- Probar cambios de horario y países distintos.

## Fase 3. Persistencia y servicios AWS

### `feat/database`

- Crear las tablas DynamoDB a partir de los patrones de acceso reales.
- Implementar repositorios DynamoDB detrás de las interfaces actuales.
- Añadir escrituras condicionales, transacciones e idempotencia.
- Definir índices para eventos publicados, reservas por cliente y movimientos por empresa.
- Persistir reseñas y favoritos con índices por evento y cliente.

### `feat/storage-s3`

- Bucket privado para imágenes.
- URLs prefirmadas para subida y consulta.
- Validación de tipo, tamaño y propietario.
- Sustituir la URL manual del formulario de evento por una carga controlada.

### `feat/notifications-sns`

- Publicar eventos de negocio en SNS y encolar el procesamiento con SQS.
- Enviar correos transaccionales con SES cuando el canal lo requiera.
- Notificar confirmación, cancelación, próximos eventos y reseñas.
- Definir destinatarios, plantillas, reintentos y DLQ.
- Añadir idempotencia para no duplicar avisos.

### `feat/observability`

- Logs estructurados con request id.
- Métricas de reservas, conflictos de cupo y errores 5xx.
- Alarmas de CloudWatch.
- Auditoría persistente de acciones administrativas.

## Fase 4. Producto

### `feat/event-management`

- Editar y despublicar eventos.
- Definir qué ocurre con las reservas activas al despublicar o cancelar.
- Añadir imágenes administradas y vista previa.
- Completar la duración del evento y los servicios incluidos.

### `feat/event-services`

- Modelo de hospedaje y transporte por empresa.
- Vinculación con eventos y disponibilidad.
- Reserva combinada y tiquetes por servicio.
- Reglas de aceptación, precio y cancelación.

### `feat/community`

- Directorio de perfiles públicos.
- Seguidores y actividad compartida.
- Moderación de reseñas y perfiles.

### `feat/waitlist`

- Lista de espera para eventos sin cupo.
- Orden de prioridad y expiración de la oferta.
- Liberar el siguiente cupo cuando una reserva se cancele.
- Notificar al cliente mediante SNS/SQS/SES.

### `feat/admin-panel`

- Panel administrativo separado del panel de empresa.
- Gestión de cuentas, empresas, eventos y reseñas.
- Auditoría de acciones administrativas.
- Métricas operativas y alertas.

### `feat/frontend-auth`

- Integrar el flujo de Cognito en la interfaz.
- Reemplazar la recuperación por ID.
- Manejar expiración de token y cierre de sesión.
- Añadir estados de cuenta bloqueada o sin verificar.

## Fase 5. Calidad y documentación

- `refactor/api-contract`: modelos de respuesta, paginación y errores estables.
- `feat/observability`: logs y métricas.
- `ci/sam-validation`: `sam validate` y `sam build` en el workflow, generando `requirements.txt` desde `uv.lock` de forma temporal.
- `fix/sam-packaging`: excluir tests, entornos virtuales y archivos de desarrollo del paquete de Lambda.
- `ci/aws-oidc`: desplegar con GitHub Actions y OIDC, sin claves estáticas.
- `feat/terraform-infrastructure`: completar Terraform con estado remoto, OIDC y aprobación. La decisión acordada es conservar SAM y Terraform; no se eliminan los archivos del remoto.
- `test/visual-regression`: capturas de referencia para las páginas principales.
- `docs/project-documentation`: mantener README, PRODUCT.md y DESIGN.md al día.

## Preguntas de negocio pendientes

Estas preguntas no deben resolverse por suposición:

1. ¿La reserva queda confirmada antes o después del pago?
2. ¿Qué ventana de cancelación aplica y con qué reembolso?
3. ¿La empresa puede cancelar un evento? ¿Qué pasa con los clientes?
4. ¿Los descuentos son acumulables con otras promociones?
5. ¿Cuál es el máximo de participantes por modalidad además del mínimo?
6. ¿El descuento se aplica por persona o al total?
7. ¿La duración del evento cambia el precio del evento o solo el de hospedaje y transporte?
8. ¿Los servicios de hospedaje y transporte requieren aceptación de la empresa o se confirman automáticamente?
9. ¿Qué moneda se usa para liquidar y cómo se registra la tasa de cambio?
10. ¿Qué datos personales se conservan y por cuánto tiempo?
