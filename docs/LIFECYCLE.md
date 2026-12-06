# Ciclo de vida de las reservas

## Modelo temporal

Cada evento nuevo guarda:

- `starts_at`: inicio real, normalizado en UTC.
- `ends_at`: finalización real, normalizado en UTC.
- `timezone`: zona IANA usada para interpretar y mostrar las horas locales.
- `date`: alias heredado del inicio, conservado para los contratos anteriores.

El frontend envía horas locales de pared (`datetime-local`) y la zona IANA. El backend las interpreta con `zoneinfo`, valida cambios de horario estacional y persiste el instante UTC. No se usa la zona del equipo del usuario.

## Estados actuales

```text
CONFIRMED -> CANCELLED
CONFIRMED -> COMPLETED
CANCELLED -> terminal
COMPLETED -> terminal
```

No se añadieron estados persistidos. Los eventos siguen usando `status: PUBLISHED`; `is_finished` es derivado de `ends_at`.

## Reservas

- Solo se reserva antes de `starts_at`.
- Una reserva nace `CONFIRMED`.
- El cupo reservado se descuenta una vez dentro de la transacción.
- Una reserva cancelada no cuenta como activa.
- Una reserva completada no libera cupo.

## Cancelación del cliente

Solo el titular puede cancelar. El backend valida:

1. La reserva existe.
2. Está `CONFIRMED`.
3. El solicitante es el titular.
4. El evento no ha comenzado.
5. `ahora <= starts_at - CANCELLATION_CUTOFF_HOURS`.
6. La asistencia no está confirmada.

Una reserva `COMPLETED` no se puede cancelar. Una reserva `CANCELLED` devuelve `404` al repetir con una clave nueva; con la misma `Idempotency-Key` devuelve el resultado anterior.

La cancelación libera el cupo exactamente una vez, registra un `LEDGER` de tipo `CANCELLATION` con estado `REVIEW` y escribe auditoría con:

- actor;
- reserva;
- estado anterior y nuevo;
- motivo opcional;
- `administrative_exception: false`;
- si el evento había comenzado;
- fecha límite de cancelación.

No hay reembolsos ni pagos reales.

## Excepción administrativa

```http
POST /admin/bookings/{booking_id}/cancel
Idempotency-Key: ...
```

Requiere rol `ADMIN`, un `reason` obligatorio y una clave de idempotencia. Permite cancelar una reserva `CONFIRMED` aunque haya pasado el plazo o el evento haya comenzado. **No** permite cancelar una reserva `CANCELLED` ni una `COMPLETED`.

La auditoría usa `BOOKING_CANCELLED_ADMIN` y marca `administrative_exception: true`. El ledger conserva el mismo significado de cancelación.

Las empresas no tienen cancelación de reservas en este contrato. Solo pueden confirmar asistencia.

## Asistencia

La empresa organizadora puede confirmar asistencia solo si:

1. La reserva existe y pertenece a uno de sus eventos.
2. Está `CONFIRMED`.
3. El evento existe.
4. `ahora >= starts_at - ATTENDANCE_OPEN_MINUTES_BEFORE`.
5. `ahora <= ends_at`.

No se puede confirmar asistencia a una reserva cancelada o ya completada. La transición es atómica y usa la versión y el estado como condición.

La auditoría registra `ATTENDANCE_CONFIRMED` con estado anterior/nuevo, fecha de asistencia y ventana aplicada.

## Liberación de cupos

- La cancelación válida descuenta `quantity` del evento.
- La cancelación repetida no vuelve a descontar.
- El cupo liberado puede reservarse de nuevo.
- La reserva y el evento se actualizan en la misma transacción.
- SQLite usa `BEGIN IMMEDIATE`; DynamoDB usa `TransactWriteItems` y condiciones de versión/estado.
- La idempotencia de las operaciones críticas se mantiene.

## Eventos antiguos sin `ends_at`

No se inventa una duración. Los registros antiguos conservan su `date` como inicio real y se leen con:

- `starts_at`: derivado del inicio existente, normalizado en UTC;
- `ends_at: null`;
- `timezone: null`;
- `is_finished: false`;
- `attendance_closes_at: null`.

La asistencia puede abrirse según `ATTENDANCE_OPEN_MINUTES_BEFORE`, pero no se cierra automáticamente porque no existe una finalización real. La interfaz muestra “Finalización no definida”. Es una compatibilidad explícita, no una hora estimada.

En SQLite, la migración añade `starts_at`, `ends_at` y `timezone` a los registros existentes sin borrar datos. En DynamoDB los atributos faltantes se resuelven en lectura; no se reemplazan registros.

## Zonas horarias y cambios estacionales

- Se usa `zoneinfo.ZoneInfo` en Python.
- Se rechazan zonas IANA inexistentes.
- Una hora local inexistente o ambigua por cambio estacional devuelve `422`.
- Se aceptan instantes con offset explícito; se normalizan a UTC.
- Las fechas se muestran con `Intl.DateTimeFormat` y `timeZone` del evento.
- Los eventos antiguos sin zona se muestran en UTC con la indicación de que la zona no está definida.

## Configuración

| Variable | Predeterminado | Rango | Efecto |
|---|---:|---:|---|
| `CANCELLATION_CUTOFF_HOURS` | 24 | 0–168 | Horas antes del inicio para cancelar como cliente |
| `ATTENDANCE_OPEN_MINUTES_BEFORE` | 120 | 0–10080 | Antelación para habilitar asistencia |
| `IDEMPOTENCY_TTL_HOURS` | 24 | 1–168 | Retención de claves de idempotencia |

`ATTENDANCE_CLOSE_HOURS_AFTER` fue eliminado de la lógica y de los ejemplos. La finalización se determina únicamente por `ends_at`.

## Frontend

- El formulario de creación pide inicio, finalización y zona IANA.
- El panel del cliente usa `can_cancel` y `cancel_blocked_reason`.
- El panel de empresa usa `can_attend` y `attendance_blocked_reason`.
- La ficha del evento usa `is_started`, `is_finished`, `ends_at` y `timezone`.
- Si falta `ends_at` o `timezone`, se muestra “No definida”; no se inventa.
- El diálogo de cancelación permite un motivo opcional.
- El backend sigue siendo la autoridad.

## Vacíos y decisiones pendientes

- No hay endpoint de edición de eventos en el contrato actual; un evento antiguo sin `ends_at` no puede completarse desde la interfaz todavía.
- No hay cron ni cierre automático de eventos.
- No hay cancelación por empresa.
- No hay reembolsos, pagos ni política comercial de devolución.
- La suite del backend cubre estos flujos en local; no se validaron contra AWS.
