# Idempotencia

EasyReserves protege las operaciones críticas con el encabezado HTTP
`Idempotency-Key`. Un reintento de la misma acción devuelve el resultado ya
confirmado y no vuelve a ejecutar la reserva, la cancelación, el ledger ni la
auditoría.

## Operaciones protegidas

| Operación | Endpoint | Alcance |
|---|---|---|
| Crear evento | `POST /events` | Empresa autenticada |
| Crear reserva | `POST /events/{event_id}/bookings` | Cliente autenticado |
| Cancelar reserva | `POST /bookings/{booking_id}/cancel` | Titular de la reserva |
| Cancelar reserva (excepción administrativa) | `POST /admin/bookings/{booking_id}/cancel` | Administrador |
| Confirmar asistencia | `POST /companies/{company_id}/bookings/{booking_id}/attendance` | Empresa organizadora |
| Registrar gasto | `POST /companies/{company_id}/events/{event_id}/expenses` | Empresa propietaria |

Los endpoints de lectura no requieren clave. Reseñas y favoritos ya tienen
restricciones de unicidad y no usan `Idempotency-Key`. La actualización de
perfil es idempotente por naturaleza en esta versión y tampoco exige la clave.

## Clave

- Obligatoria en las operaciones de la tabla.
- Longitud: 8 a 128 caracteres.
- Caracteres permitidos: letras, números, `.`, `_`, `-` y `:`.
- Se asocia a `owner_id + operación + clave`; dos usuarios pueden usar la misma
  clave sin colisionar.
- No se aceptan valores vacíos, demasiado largos ni con espacios.
- El frontend genera un UUID por acción lógica y lo conserva mientras la acción
  no haya terminado correctamente.

Cabecera:

```http
Idempotency-Key: 8b9f6a2e-4e5f-4a3c-9d1f-0a1b2c3d4e5f
```

## Huella de la solicitud

La huella es un SHA-256 del contenido canónico de la operación:

- operación lógica y método;
- identificadores de ruta;
- cuerpo normalizado;
- usuario autenticado.

Misma clave y misma huella: se devuelve el resultado almacenado. Misma clave y
huella distinta: `409`.

## Persistencia

### SQLite

- Tabla `idempotency(owner_id, operation, key, fingerprint, status_code, response, created_at, expires_at)`.
- Clave primaria compuesta por usuario, operación y clave.
- La clave y la operación de negocio se insertan en la misma transacción
  `BEGIN IMMEDIATE`.
- Si la operación falla, el rollback elimina también la clave.
- La clave sobrevive a reinicios del backend.
- Los registros vencidos se ignoran al leer y se reemplazan al volver a usar la
  misma clave.

### DynamoDB

- Item `IDEMPOTENCY#<owner_id>` / `<operación>#<clave>`.
- La escritura de idempotencia forma parte del mismo `TransactWriteItems` que
  el evento, la reserva, el tiquete, el ledger y la auditoría.
- `ConditionExpression: attribute_not_exists(pk) OR #expires_at <= :now`
  impide que dos solicitudes simultáneas ejecuten la operación dos veces. La
  segunda condición permite reutilizar la clave después del vencimiento.
- El atributo `expires_at` es también el atributo TTL de la tabla.
- No se depende de `ClientRequestToken` como único mecanismo; se usa además
  para reintentos internos de la misma transacción.

## Expiración

La retención por defecto es de **24 horas**, configurable con
`IDEMPOTENCY_TTL_HOURS` entre 1 y 168 horas.

- Dentro de la ventana, una repetición devuelve el resultado almacenado.
- Después de la ventana, la clave puede reutilizarse como una operación nueva.
- SQLite limpia de forma oportunista el registro vencido cuando se vuelve a usar
  la clave.
- DynamoDB usa TTL nativo; la eliminación de TTL puede tardar, por eso la
  condición y la lectura también comparan `expires_at`.

## Respuestas

| Caso | HTTP | Resultado |
|---|---|---|
| Primera operación exitosa | 200 | Resultado normal |
| Misma clave y mismo contenido | 200 | Resultado almacenado; no se repite el efecto |
| Misma clave y contenido distinto | 409 | No se ejecuta |
| Misma clave en proceso concurrente | 409 | Se informa conflicto; se puede reintentar con la misma clave |
| Falta la clave o es inválida | 400 | No se ejecuta |
| Error de negocio definitivo | 4xx | No se registra resultado; el cliente puede corregir y reintentar |
| Error recuperable de persistencia | 503 | No se registra resultado; se puede reintentar con la misma clave |

Solo se registran resultados exitosos. Un error de cupos, permisos, validación
o fecha no ocupa la clave: el cliente puede corregir la solicitud y reintentar.
Un fallo recuperable tampoco se registra, para que el reintento sea seguro.

## Frontend

`frontend/src/lib/api.ts` envía `Idempotency-Key` en las operaciones críticas.
`frontend/src/hooks/useIdempotencyKey.ts` conserva la clave por alcance lógico:

- misma reserva, cancelación, asistencia, gasto o evento: misma clave;
- cambio de contenido o de recurso: clave nueva;
- éxito: se descarta la clave;
- error de red o `503`: se conserva para el reintento.

Los botones de envío siguen usando el estado de mutación para evitar dobles
clics. No se cambió el diseño visual.

## Cobertura de pruebas

`backend/tests/test_idempotency.py` contiene casos para:

- clave ausente o inválida;
- repetición con la misma clave y el mismo contenido;
- misma clave con contenido diferente;
- aislamiento entre usuarios;
- concurrencia con la misma clave;
- cancelación y asistencia repetidas;
- gasto y evento repetidos;
- fallo intermedio y reintento con la misma clave;
- persistencia SQLite tras reabrir;
- expiración;
- condición y TTL de DynamoDB con una tabla simulada;
- repetición HTTP de una reserva.

Estos casos forman parte de la suite del backend en local. No se validaron contra AWS ni contra la base SQLite existente.

## Limitaciones

- No se implementó una clave de idempotencia en el contrato de `PATCH /users`.
- La ventana de 24 horas es una decisión de producto; debe revisarse según el
  tiempo máximo de reintento aceptado.
- Un navegador que recarga la página pierde la clave en memoria. El cliente
  debe iniciar una acción nueva; no se persiste en `localStorage`.
- La tabla SQLite es local; no coordina varias máquinas.
- DynamoDB no se probó contra AWS ni DynamoDB Local.
- No se registran errores de negocio; la política está documentada arriba.
