# Persistencia

EasyReserves usa una capa de repositorios desacoplada. Los servicios no conocen SQLite ni DynamoDB: trabajan con los contratos de `backend/app/repositories/base.py` y con una unidad de trabajo común (`Transaction`).

## Proveedores

| Proveedor | Ambiente | Uso |
|---|---|---|
| `sqlite` | `APP_ENV=local` | Archivo local; sobrevive reinicios; sin AWS. |
| `dynamodb` | local con DynamoDB Local, staging y producción | Tabla única con GSIs. |

`PERSISTENCE_PROVIDER` selecciona el proveedor. `Settings.validate()` rechaza SQLite en staging/producción y exige `DYNAMODB_TABLE_NAME` y `AWS_REGION` cuando se usa DynamoDB.

DynamoDB Local se mantiene soportada mediante `DYNAMODB_ENDPOINT_URL`, pero no es el valor por defecto porque exige Java o un contenedor y complica el arranque local. SQLite usa la biblioteca estándar, no añade dependencias y permite el mismo contrato de repositorio. La diferencia de motor queda aislada en `repositories/sqlite.py` y `repositories/dynamodb.py`.

SQLite y DynamoDB son los únicos proveedores de persistencia.

## Implementación local

- Archivo por defecto: `backend/.local/easyreserves.sqlite3`.
- Tabla `records(collection, id, data, version)` con índice por colección.
- Tabla `unique_keys(collection, key, item_id)` para correo, sujeto, reseña por cliente/evento, favorito y código de tiquete.
- Tabla `idempotency(owner_id, operation, key, fingerprint, status_code, response, created_at, expires_at)` para las operaciones críticas.
- Tabla `notifications` para el Outbox: payload JSON, estado, intentos, próximo intento, lease, deduplicación única y versión. Índices por estado/próximo intento, estado/lease y destinatario/fecha. Se crea con `CREATE TABLE IF NOT EXISTS`; no se reinicializa la base.
- Cada entidad se guarda como documento JSON; las consultas especializadas filtran la colección.
- `BEGIN IMMEDIATE` al inicio de cada operación compuesta. La base adquiere el bloqueo de escritura antes de leer el estado que se va a modificar.
- `PRAGMA busy_timeout` con `SQLITE_BUSY_TIMEOUT_MS` (5000 ms por defecto) y `journal_mode=WAL`.
- Rollback completo si falla cualquier escritura o condición de negocio dentro de la transacción.
- La base está ignorada por Git.
- El seed es idempotente y no sobrescribe registros existentes.
- Al abrir SQLite se migran los eventos antiguos: se deriva `starts_at` desde `date`, se normaliza a UTC y se añaden `ends_at=None` y `timezone=None`. No se estima una finalización ni se borran datos; la versión del registro se incrementa.

El `RLock` del proceso sigue existiendo para ordenar hilos y reutilizar una conexión, pero no es la única protección: el bloqueo de escritura de SQLite cubre varias instancias del backend sobre el mismo archivo.

## Tabla DynamoDB

Tabla única `easyreserves-<ambiente>` con `pk`/`sk` y tres GSIs. Cada entidad guarda sus campos en el mapa `data`; las claves de índice se escriben junto al registro. Los eventos nuevos escriben `starts_at`, `ends_at` y `timezone`; los registros antiguos que no los tienen se leen con `starts_at` derivado de `date`, `ends_at=None` y `timezone=None`, sin reemplazar el item.

| Entidad | PK | SK | Índice / consulta |
|---|---|---|---|
| Usuario | `USER#<id>` | `PROFILE` | GSI1 `EMAIL#<email>`, GSI2 `AUTH#<subject>`, GSI3 `USERS` |
| Evento | `EVENT#<id>` | `META` | GSI1 `EVENTS` por fecha, GSI2 `COMPANY#<id>` |
| Reserva | `BOOKING#<id>` | `META` | GSI1 cliente, GSI2 empresa, GSI3 evento |
| Movimiento | `EVENT#<event_id>` | `LEDGER#<created>#<id>` | Query por evento |
| Reseña | `EVENT#<event_id>` | `REVIEW#<customer_id>` | Query por evento; unicidad por cliente/evento |
| Favorito | `CUSTOMER#<customer_id>` | `FAVORITE#<event_id>` | Query por cliente; unicidad por evento |
| Auditoría | `AUDIT#<tipo>#<id>` | `AUDIT#<created>#<id>` | Query por entidad |
| Bloqueo de correo | `EMAIL#<email>` | `LOCK` | Solo transacción |
| Bloqueo de sujeto | `AUTH#<subject>` | `LOCK` | Solo transacción |
| Bloqueo de tiquete | `TICKET#<codigo>` | `LOCK` | Solo transacción |
| Idempotencia | `IDEMPOTENCY#<owner_id>` | `<operación>#<clave>` | TTL `expires_at` |
| Notificación | `NOTIFICATION#<id>` | `META` | GSI1 `NOTIFICATIONS` por vencimiento; GSI2 por dueño |

Índices declarados en SAM:

- `GSI1`: email de usuario, listado de eventos, reservas por cliente.
- `GSI2`: sujeto autenticado, eventos/reservas por empresa.
- `GSI3`: usuarios, reservas por evento.

El Outbox reutiliza GSI1 con la partición `NOTIFICATIONS` y GSI2 con `NOTIFICATION_OWNER#<owner_id>`; no requiere un GSI nuevo. La cola usa `gsi1sk = DUE#<fecha>#<id>` y los terminales no conservan GSI1.

No se usan `Scan` en las rutas de la API. Las consultas se hacen con `GetItem`, `Query` o claves exactas. El `clear` de pruebas no está disponible en DynamoDB; la suite local usa SQLite en memoria.

### Unicidad de identidad

El correo y el `auth_subject` se reservan en la misma tabla y en la misma transaccion que el usuario:

| Registro | PK | SK | Contenido |
|---|---|---|---|
| Correo | `EMAIL#<correo_normalizado>` | `LOCK` | `{"user_id": "<id>"}` |
| Sujeto | `AUTH#<subject>` | `LOCK` | `{"user_id": "<id>"}` |

La creacion del usuario, sus dos bloqueos y la auditoria usan `TransactWriteItems` con `attribute_not_exists(pk)`. Una actualizacion que cambia correo o sujeto elimina el bloqueo anterior y crea el nuevo dentro de la misma transaccion. Si el bloqueo nuevo pertenece a otra cuenta, la condicion falla y no se modifica nada.

Las busquedas de identidad (`get_user_by_email`, `get_user_by_auth_subject`) leen el bloqueo por clave primaria con `ConsistentRead=True` y despues cargan el usuario. Los GSI siguen escribiendose para consultas secundarias, pero no son la autoridad de disponibilidad ni de resolucion de identidad.

El correo se normaliza con `strip()` y minusculas antes de calcular la clave, en SQLite y DynamoDB. El `auth_subject` es opaco: se conserva exactamente como lo entrega el token.

### Migración de bloqueos históricos

Los usuarios creados antes de este modelo pueden no tener registros `LOCK`. Como la identidad se resuelve por `EMAIL#<correo>` y `AUTH#<subject>`, un usuario sin bloqueo no se encuentra por esas claves y no debe recibir tráfico hasta completar la migración. La migración es una operación de mantenimiento, no una ruta de la API. No se ejecutó contra AWS.

#### 1. Preparación y exportación de solo lectura

- Ejecutar en una ventana de mantenimiento o antes de habilitar las lecturas por bloqueo. Si hay escrituras concurrentes, pausar creación y actualización de perfiles; las condiciones de la migración protegen la unicidad, pero no resuelven una decisión de negocio sobre dos cuentas en conflicto.
- Exportar los usuarios con una lectura de solo lectura: export nativo de DynamoDB a S3 o un trabajo administrativo paginado. No se usa `Scan` en la API.
- Conservar el export y el resultado de la verificación fuera del repositorio. No incluir correos, documentos ni datos personales en logs.
- No modificar los registros de usuario durante la migración: los bloqueos son aditivos y no reemplazan `email`, `auth_subject` ni `version`.

#### 2. Clasificación de registros

Para cada usuario exportado calcular:

- `user_id` desde la clave `USER#<id>`.
- Correo normalizado con `strip()` y minúsculas. Si el correo no es válido, no se crea bloqueo de correo.
- Subject efectivo: `auth_subject` o, como compatibilidad, `cognito_sub`. El subject es opaco: no se recorta ni se cambia de mayúsculas.
- Si `auth_subject` y `cognito_sub` existen y son distintos, es un registro inconsistente: no se elige uno automáticamente.

Clasificar en:

| Caso | Acción |
|---|---|
| Usuario completo y único | Crear los bloqueos que falten. |
| Sin correo | No crear bloqueo de correo; crear el de subject si existe. Reportar la cuenta. |
| Sin subject | No crear bloqueo de subject; crear el de correo si existe. Reportar que no podrá autenticarse con Cognito hasta vincularlo. |
| Correo inválido | No crear bloqueo de correo. Reportar. |
| Sin `id` o sin clave `USER#` | No se puede direccionar el registro. Reportar y no adivinar. |
| `auth_subject` distinto de `cognito_sub` | Reportar; no crear ni borrar bloqueos hasta decidir cuál es la identidad válida. |

#### 3. Detección de conflictos antes de escribir

Agrupar por correo normalizado y por subject efectivo. Si un grupo tiene más de un `user_id`:

- No crear bloqueos para ninguno de los implicados en esa clave.
- Reportar todos los `user_id`, la clave y el origen del dato.
- No elegir un ganador por antigüedad, por rol ni por orden de exportación. Es una decisión de producto y seguridad que requiere revisión manual.

Comprobar también los bloqueos ya existentes:

- `LOCK` ausente: se puede crear.
- `LOCK` presente con el mismo `user_id`: ya está migrado; se omite.
- `LOCK` presente con otro `user_id`: conflicto; no se sobrescribe y se detiene la migración de ese usuario.
- `LOCK` que apunta a un usuario inexistente: se reporta; no se reutiliza automáticamente.

#### 4. Ejecución idempotente

Para cada usuario sin conflictos, calcular qué bloqueos faltan y ejecutar una sola transacción `TransactWriteItems` con solo esos `Put`:

- `Put` del bloqueo de correo faltante, si hay correo válido, con condición `attribute_not_exists(pk)`.
- `Put` del bloqueo de subject faltante, si hay subject, con condición `attribute_not_exists(pk)`.
- Ninguna escritura sobre el perfil del usuario.

La transacción es atómica: si alguna condición falla, no se crea ninguno de los bloqueos de esa transacción. Si ambos ya existen con el mismo `user_id`, el usuario se considera migrado. Repetir la migración completa debe ser seguro y no debe duplicar ni borrar bloqueos.

#### 5. Reanudación segura

- Procesar en orden determinista por `USER#<id>` y en lotes pequeños.
- Registrar el último usuario confirmado en un punto de control externo al repositorio. Un usuario solo se marca como completado después de que su transacción haya terminado correctamente.
- Si el proceso se interrumpe, reanudar desde el punto de control o repetir desde el inicio: la condición `attribute_not_exists(pk)` y la comprobación de propiedad hacen que la repetición sea idempotente.
- Si aparece un conflicto, continuar solo con usuarios no relacionados y dejar el conflicto para revisión. No resolverlo automáticamente.

#### 6. Verificación antes de cambiar el tráfico

- Leer cada bloqueo con consistencia fuerte y comprobar que `data.user_id` coincide con el usuario.
- Comprobar que cada usuario con correo o subject tiene el bloqueo correspondiente y que no hay bloqueos huérfanos.
- Comparar los conteos del export con los bloqueos creados y los omitidos.
- Ejecutar una prueba de lectura por correo y por subject para una muestra de usuarios.
- Solo entonces habilitar las lecturas por bloqueo y el tráfico normal.

#### 7. Rollback

La migración no borra datos. Si se creó un bloqueo incorrecto, se deshabilita el tráfico, se investiga y se elimina solo con autorización explícita y auditoría. No se borran bloqueos cuyo `user_id` no coincida con el usuario revisado.

Los conflictos históricos requieren una decisión manual. La migración no se ejecutó contra AWS y no sustituye una validación real con datos de producción.

## Concurrencia y atomicidad

- **Reserva:** `TransactWriteItems` actualiza el evento con condición `reserved + cantidad <= capacity`, crea la reserva y el bloqueo del tiquete, inserta el ledger y la auditoría. La versión del evento también es condición. Todo o nada.
- **Cancelación:** la reserva se actualiza solo si está `CONFIRMED` y conserva su versión; el evento se actualiza con condición `reserved >= cantidad`; el ledger de cancelación y la auditoría entran en la misma transacción. Una segunda cancelación no libera cupo.
- **Asistencia:** la reserva pasa a `COMPLETED` solo desde `CONFIRMED` y con la versión leída; la auditoría y la notificación entran en la transacción.
- **Notificaciones:** la reserva, cancelación, asistencia y creación de evento insertan el Outbox en la misma transacción. DynamoDB reutiliza GSI1 como cola `NOTIFICATIONS` y GSI2 para el dueño; el reclamo usa una escritura condicionada por `version`/`status` y lease.
- **Usuarios:** la creación usa un bloqueo de correo y otro de sujeto con `attribute_not_exists(pk)`. La actualización exige la versión leída y mueve los bloqueos si cambia el correo o el sujeto. La eliminación exige la versión y solo borra bloqueos cuyo `data.user_id` coincide.
- **Sin operaciones duplicadas:** antes de llamar a `TransactWriteItems`, la transacción rechaza dos operaciones sobre la misma clave `(pk, sk)` y más de 100 operaciones. DynamoDB no permite modificar el mismo elemento dos veces en una transacción; un error de construcción falla localmente en lugar de depender de AWS.
- **Reseñas y favoritos:** la clave de DynamoDB ya es única por cliente/evento; SQLite usa `unique_keys`. Dos solicitudes simultáneas no crean dos filas.
- **Versiones:** eventos, reservas y usuarios guardan `version`. Las escrituras de negocio reciben la versión leída y fallan si cambió. Los documentos antiguos sin `version` se tratan como versión 0.
- **Reintentos:** la transacción DynamoDB usa un `ClientRequestToken` estable para sus reintentos internos. SQLite espera el bloqueo con `busy_timeout`.
- **Idempotencia:** la clave y el resultado se escriben en la misma transacción. SQLite usa la clave primaria `(owner_id, operation, key)`; DynamoDB incluye el item en `TransactWriteItems` con condición `attribute_not_exists(pk) OR expires_at <= :now` y TTL.
- **Errores:** un conflicto de cupo, estado, versión o unicidad produce `409`; una contención recuperable produce `503`. La capa HTTP no expone detalles internos de DynamoDB.

Las lecturas de identidad por clave primaria usan consistencia fuerte. Los GSI se usan para consultas secundarias y pueden ser eventualmente consistentes; una lectura previa no se considera autoritativa para reservar un identificador. Las condiciones de escritura son la garantia real de unicidad.

## Entidades persistidas

- Usuarios y perfiles, incluidos `CLIENT`, `COMPANY` y `ADMIN`.
- Empresas: son usuarios con rol `COMPANY`; no hay una tabla separada.
- Eventos.
- Reservas; el tiquete se guarda dentro de la reserva (código y estado).
- Movimientos contables.
- Reseñas.
- Favoritos.
- Auditoría de registro, perfil, evento, reserva, cancelación, asistencia, gasto, reseña y favorito.

## Estados de reserva

```text
CONFIRMED -> CANCELLED
CONFIRMED -> COMPLETED
CANCELLED -> (terminal)
COMPLETED -> (terminal)
```

El backend valida la transición y la escritura condicional la vuelve a validar. No existe todavía un estado de pago.

## Integridad

- Los IDs actuales se conservan.
- `put` genérico es un upsert administrativo para seed y pruebas. Las operaciones de negocio usan `repositories.transaction()`.
- La reserva y la cancelación ya no dependen de un lock de proceso como única protección.
- La idempotencia HTTP cubre las operaciones críticas; el detalle de clave, TTL y respuestas está en `docs/IDEMPOTENCY.md`.
- Las reglas actuales permiten más de una reserva del mismo cliente para un evento si se usan claves distintas.
- La migración automática de SQLite añade la columna `version`, crea las tablas de claves e idempotencia, reconstruye las claves únicas y completa los campos temporales de eventos antiguos. No borra ni reinicializa la base.

## Configuración local

```bash
cp .env.local.example .env
cp frontend/.env.local.example frontend/.env
cd backend
uv sync
cd ..
pnpm dev
```

`.env` local:

```env
APP_ENV=local
AUTH_PROVIDER=local
PERSISTENCE_PROVIDER=sqlite
SQLITE_PATH=.local/easyreserves.sqlite3
SQLITE_BUSY_TIMEOUT_MS=5000
```

No se necesitan credenciales AWS. El archivo SQLite se crea al arrancar.

## DynamoDB Local

Opcional:

```env
APP_ENV=local
AUTH_PROVIDER=local
PERSISTENCE_PROVIDER=dynamodb
DYNAMODB_TABLE_NAME=easyreserves-local
DYNAMODB_ENDPOINT_URL=http://127.0.0.1:8001
AWS_REGION=us-east-1
```

DynamoDB Local requiere credenciales ficticias en el proceso (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`) y crear la tabla con sus GSIs. No se incluyen credenciales en el repositorio. Es una alternativa, no el camino probado.

## AWS

Variables:

- `PERSISTENCE_PROVIDER=dynamodb`
- `DYNAMODB_TABLE_NAME`
- `AWS_REGION` (la Lambda lo recibe del runtime)
- `COGNITO_*`

La plantilla SAM declara la tabla, los GSIs, cifrado, PITR, protección de borrado y permisos mínimos para la Lambda, incluidas las operaciones transaccionales. No se desplegó. La tabla usa `PAY_PER_REQUEST`. No hay credenciales estáticas.

## Cobertura de pruebas

- `tests/test_persistence.py`: CRUD SQLite, reapertura, relaciones, auditoría, serialización DynamoDB y validación de ambientes.
- `tests/test_concurrency.py`: último cupo, cancelación repetida, correo/reseña/favorito duplicados, rollback intermedio, versiones, dos conexiones SQLite y condiciones/`ClientRequestToken` de DynamoDB con una tabla simulada.
- `tests/test_dynamodb_users.py`: actualización sin cambiar correo ni subject, cambio de correo, cambio de subject, actualización concurrente del mismo usuario, dos usuarios con el mismo correo o subject, liberación de bloqueos, eliminación, rechazo de operaciones duplicadas y reintento con el mismo `ClientRequestToken`. Usa una tabla transaccional simulada, sin AWS.
- `tests/test_cognito_tokens.py`: validación criptográfica local de access e ID tokens con claves RSA generadas en la prueba, coincidencia de `sub`, audiencia, emisor, expiración y firma. No usa Cognito real.
- `tests/test_idempotency.py`: clave ausente/ inválida, replay, conflicto, aislamiento por usuario, concurrencia, cancelación/asistencia/gasto/evento repetidos, fallo intermedio, reinicio SQLite, TTL y condición DynamoDB.
- `tests/test_api.py`: flujos HTTP con repositorios SQLite en memoria.
- `tests/test_auth_local.py`: autenticación local.

La suite local usa SQLite en memoria y dobles de DynamoDB y Cognito; no requiere AWS, Cognito real, credenciales externas ni la base SQLite existente.

## Limitaciones

- SQLite local no es el motor de producción.
- DynamoDB no se probó contra AWS ni contra DynamoDB Local. El diseño transaccional se apoya en una tabla simulada; no se validó con el servicio real.
- No hay migraciones versionadas ni una herramienta de esquema.
- La clave de idempotencia en el navegador vive en memoria; una recarga de página la pierde.
- No hay una decisión de producto sobre reservas duplicadas del mismo cliente con claves distintas.
- La auditoría se escribe, pero no hay panel administrativo para consultarla.
- Las lecturas por clave usan consistencia fuerte; los GSI son eventualmente consistentes y no son la autoridad de identidad.
- Los datos locales persisten entre reinicios en el archivo SQLite; si se borra `.local/`, se recrean con el seed.
