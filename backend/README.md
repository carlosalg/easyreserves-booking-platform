# Backend de EasyReserves

API en Python 3.11 con FastAPI. Es un prototipo: guarda los datos en memoria y no tiene autenticación real. El frontend la consume desde React/Vite.

## Instalación y ejecución

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload
```

La API queda en `http://127.0.0.1:8000` y la documentación en `http://127.0.0.1:8000/docs`.

Para cargar variables desde la raíz del repositorio:

```bash
uv run uvicorn app.main:app --reload --env-file ../.env
```

## CORS

El frontend local corre en otro origen. Por defecto se permiten:

- `http://localhost:5173` y `http://127.0.0.1:5173` (Vite dev).
- `http://localhost:4173` y `http://127.0.0.1:4173` (Vite preview).

Se pueden cambiar con la variable `FRONTEND_ORIGINS`, separada por comas, antes de arrancar uvicorn. No se permiten credenciales de navegador porque la API no usa cookies.

## Pruebas

```bash
cd backend
uv run pytest
```

La suite cubre reglas de reserva, cancelación, asistencia, perfiles, recomendaciones, CORS, filtrado de datos privados, reservas por cliente y empresa, favoritos, reseñas y finanzas. Son 27 pruebas.

## Datos de demostración

Con el backend en marcha:

```bash
uv run python scripts/seed_demo.py
```

El script usa los endpoints HTTP reales para crear una empresa, una clienta, seis eventos, una reserva y un favorito. Imprime los identificadores de las cuentas para entrar desde el frontend con «Ya tengo cuenta». Al reiniciar el proceso se pierden.

## Estructura

- `app/main.py`: crea la aplicación, registra CORS y routers, y expone `handler` para Lambda.
- `app/api/routes/`: endpoints agrupados por recurso.
- `app/core/`: configuración, CORS y utilidades de fechas.
- `app/models/`: entidades que representan los registros del dominio.
- `app/repositories/`: almacén en memoria con la misma interfaz que se usará para DynamoDB.
- `app/schemas/`: modelos Pydantic de entrada.
- `app/services/`: reglas de negocio de usuarios, eventos, reservas, empresas, perfiles, recomendaciones, reseñas y favoritos.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/health` | Estado de la API |
| POST | `/users` | Registro de clientes y empresas; devuelve una vista sin documento ni dirección |
| GET | `/users/{id}` | Vista de cuenta para recuperar la sesión local |
| PATCH | `/users/{id}` | Edición de nombre, biografía, avatar, zona y actividad pública |
| GET | `/events` | Listado de eventos con empresa, calificación y cupos disponibles |
| GET | `/events/{id}` | Detalle de un evento |
| POST | `/events` | Creación de eventos |
| POST | `/events/{event_id}/bookings` | Creación de reservas |
| POST | `/bookings/{booking_id}/cancel?customer_id=` | Cancelación por el titular |
| GET | `/bookings/{booking_id}/ticket` | Resumen del tiquete |
| GET | `/clients/{customer_id}/bookings` | Reservas del cliente |
| GET | `/clients/{customer_id}/favorites` | Eventos favoritos |
| POST | `/clients/{customer_id}/favorites/{event_id}` | Guardar favorito |
| DELETE | `/clients/{customer_id}/favorites/{event_id}` | Quitar favorito |
| GET | `/clients/{customer_id}/recommendations` | Recomendaciones |
| GET | `/companies/{company_id}/dashboard` | Resumen de la empresa |
| GET | `/companies/{company_id}/bookings` | Reservas de los eventos de la empresa |
| GET | `/companies/{company_id}/finance` | Ventas, cancelaciones, gastos y movimientos |
| POST | `/companies/{company_id}/events/{event_id}/expenses` | Registrar gasto |
| POST | `/companies/{company_id}/bookings/{booking_id}/attendance` | Confirmación de asistencia |
| GET | `/profiles/{user_id}` | Perfil público |
| GET | `/events/{event_id}/reviews` | Reseñas de un evento |
| POST | `/events/{event_id}/reviews` | Reseña de un cliente que asistió |

Los identificadores de cliente y empresa se aceptan desde la petición. No hay JWT, Cognito ni validación de permisos. Tampoco hay paginación. Estas limitaciones están en [docs/STATUS.md](../docs/STATUS.md).

## Reglas actuales

- `quantity` debe ser mayor que 0 y menor o igual a 300.
- `INDIVIDUAL`: mínimo 1, sin descuento.
- `PAREJA`: exactamente 2 personas, 5 % de descuento.
- `FAMILIAR`: mínimo 3, 10 % de descuento.
- `ESCOLAR`: mínimo 20, 20 % de descuento.
- La reserva se rechaza si no hay cupo suficiente.
- La reserva nace `CONFIRMED`; no hay estado de pago.
- Solo el titular cancela una reserva confirmada; se libera el cupo y se registra un movimiento `CANCELLATION` en revisión.
- Solo la empresa organizadora marca la asistencia; la reserva pasa a `COMPLETED`.
- Solo un cliente con una reserva `COMPLETED` puede reseñar, una vez por evento.
- Los gastos se registran con importe positivo y quedan asociados al evento.

## Persistencia

`app/repositories/memory.py` implementa un almacén en memoria con bloqueo para operaciones concurrentes dentro de un mismo proceso. No sustituye a una base de datos: al reiniciar se pierden los datos y varias instancias de Lambda no comparten estado.

La creación de reservas usa un bloqueo para que la comprobación y la actualización de cupos no se intercalen entre hilos. En producción debe resolverse con una escritura condicional o una transacción de DynamoDB.

## AWS Lambda

`app/main.py` expone `handler` mediante Mangum. La plantilla `infrastructure/template.yaml` apunta a `app.main.handler` y usa Python 3.11.

## Dependencias

La única fuente de verdad es `pyproject.toml` con `uv.lock`:

```bash
uv add paquete
uv add --dev paquete
uv sync
```

No se versiona `requirements.txt`. Si se necesita empaquetar con AWS SAM, se genera de forma temporal desde el lock y se elimina al terminar:

```bash
uv export --frozen --format requirements-txt --no-hashes --no-dev --output-file requirements.txt
sam build --template ../infrastructure/template.yaml
rm requirements.txt
```

En Windows, `rm` se puede sustituir por `Remove-Item`. El archivo generado está excluido por `.gitignore`; no debe convertirse en una segunda lista de dependencias.

## Pendiente

- Autenticación con Cognito y autorización por propietario del recurso.
- DynamoDB con escrituras condicionales, idempotencia y transacciones.
- Representación precisa del dinero.
- Fechas con zona horaria explícita.
- Modelos de respuesta, paginación y errores estables.
- Carga de imágenes en S3.
- Servicios de hospedaje y transporte.
- Edición y despublicación de eventos.
- Contabilidad fiscal, pagos y reembolsos.
