# EasyReserves

EasyReserves es una aplicación web para descubrir eventos, reservar cupos y gestionar la operación de empresas que organizan experiencias. El frontend está construido con React, Vite y TypeScript; la API está hecha con FastAPI y guarda los datos en memoria.

**Estado:** prototipo local conectado de extremo a extremo. El frontend consume la API real. No hay autenticación, pagos, persistencia compartida ni despliegue en AWS. Los datos se pierden al reiniciar el backend.

## Qué resuelve

Un cliente necesita encontrar un plan, saber si quedan cupos, reservar y conservar un comprobante. Una empresa necesita publicar eventos, controlar la ocupación, confirmar asistentes y revisar sus movimientos. EasyReserves reúne las dos experiencias en una sola aplicación con una identidad visual común.

La cartelera pública es editorial y visual. La mesa de operación de la empresa es más densa y funcional. La dirección de diseño está documentada en [DESIGN.md](DESIGN.md) y el producto en [PRODUCT.md](PRODUCT.md).

## Funcionalidades

### Cliente

- Registro y sesión local identificada por el ID de la cuenta.
- Exploración de eventos publicados con búsqueda, filtros por ciudad, categoría y fechas, y orden por fecha o precio.
- Ficha de evento con cartel, información práctica, empresa organizadora y reseñas.
- Reserva con modalidad Individual, Pareja, Familiar o Escolar, con sus descuentos y validaciones del servidor.
- Tiquete con código, titular, cantidad, modalidad, estado y opción de impresión.
- Panel con próxima experiencia, reservas, cancelación, favoritos, recomendaciones y perfil.
- Perfil editable y perfil público con actividad opcional.
- Reseñas después de que la empresa confirma la asistencia.

### Empresa

- Registro y perfil público de la empresa.
- Publicación de eventos con fecha, lugar, precio, cupo, descripción e imagen por URL.
- Panel de operación con próximo evento, ocupación, reservas activas, asistentes y ventas registradas.
- Listado de reservas por evento y confirmación de asistencia.
- Exportación de reservas a CSV.
- Finanzas por evento: ventas registradas, cancelaciones, gastos y resultado operativo.
- Registro de gastos.

### API

La API expone usuarios, eventos, reservas, empresas, perfiles, recomendaciones, reseñas y favoritos. Está centralizada en `frontend/src/lib/api.ts`; ningún componente hace `fetch` directamente. Los contratos están tipados en `frontend/src/lib/types.ts`.

## Tecnologías

- **Frontend:** React 19, Vite 6, TypeScript, React Router, TanStack Query, Lucide y CSS propio con tokens.
- **Dependencias del frontend:** `pnpm` con `pnpm-lock.yaml` en `frontend/` y `frontend/tests/`.
- **Backend:** Python 3.11, FastAPI, Pydantic v2, Mangum para Lambda.
- **Dependencias del backend:** `uv` con `pyproject.toml` y `uv.lock`. `uv.lock` es la única fuente de versiones Python.
- **Pruebas:** `pytest`, compilación de TypeScript y flujos E2E con Playwright.
- **Infraestructura:** AWS SAM. No se despliega en esta tarea.

## Estructura

```text
EasyReserves/
├── backend/
│   ├── app/
│   │   ├── api/routes/      endpoints HTTP
│   │   ├── core/            configuración, CORS y fechas
│   │   ├── models/          entidades del dominio
│   │   ├── repositories/    almacenamiento en memoria
│   │   ├── schemas/         validación de entrada
│   │   ├── services/        reglas de negocio
│   │   └── main.py          aplicación y handler Lambda
│   ├── scripts/seed_demo.py datos de demostración por la API
│   ├── tests/
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── components/      sistema visual y componentes compartidos
│   │   ├── hooks/           consultas y mutaciones por dominio
│   │   ├── lib/             API, tipos, formato, validación y filtros
│   │   ├── pages/           rutas públicas y de empresa
│   │   ├── state/           sesión y notificaciones
│   │   └── styles/          tokens y estilos
│   ├── public/posters/      carteles de los datos de demostración
│   ├── tests/e2e-app.js     flujos de extremo a extremo
│   ├── pnpm-lock.yaml
│   └── package.json
├── scripts/dev.mjs          orquestador de API y frontend
├── package.json             comando raíz `pnpm dev`
├── docs/
├── infrastructure/
├── PRODUCT.md
├── DESIGN.md
└── .github/workflows/validate.yml
```

## Requisitos

- Python 3.11 y [uv](https://docs.astral.sh/uv/).
- Node.js 22 o superior.
- [pnpm](https://pnpm.io/installation) 11. Se recomienda activarlo con Corepack:
  `corepack enable` y `corepack prepare pnpm@11.4.0 --activate`.
- Un navegador moderno.

## Ejecución local

Instala dependencias y prepara el entorno una sola vez:

```bash
pnpm --dir frontend install
cp frontend/.env.example frontend/.env
cd backend
uv sync
cd ..
```

En Windows, `cp` se puede sustituir por `Copy-Item`.

Desde la raíz del repositorio:

```bash
pnpm dev
```

El comando inicia ambos servicios, muestra su salida y los detiene juntos con `Ctrl+C`:

- Frontend: `http://127.0.0.1:5173`
- API: `http://127.0.0.1:8000`
- Documentación de la API: `http://127.0.0.1:8000/docs`

La variable `VITE_API_URL` define la URL de la API; si no se configura, se usa `http://127.0.0.1:8000`. El backend permite por defecto los orígenes `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:4173` y `http://127.0.0.1:4173`. Se pueden cambiar con `FRONTEND_ORIGINS`.

### Datos de demostración

Con la aplicación en marcha:

```bash
cd backend
uv run python scripts/seed_demo.py
```

El script crea una empresa, una clienta, seis eventos, una reserva y un favorito usando los mismos endpoints que el frontend. Imprime los identificadores de las cuentas; se pueden usar en «Ya tengo cuenta». Los datos se pierden al reiniciar el backend.

## Pruebas

Backend:

```bash
cd backend
uv run pytest
```

Frontend: comprobación de tipos y build:

```bash
pnpm --dir frontend typecheck
pnpm --dir frontend build
```

Flujos E2E (requieren API y frontend en marcha):

```bash
pnpm --dir frontend/tests install
pnpm --dir frontend/tests exec playwright install chromium
APP_URL=http://127.0.0.1:5173 API_URL=http://127.0.0.1:8000 pnpm --dir frontend/tests test
```

La suite recorre registro de empresa, publicación de evento, registro de cliente, reserva, tiquete, cancelación, favoritos, perfil, asistencia, reseña, gasto, finanzas y comprobaciones responsive. Crea sus propios usuarios y eventos; no depende de los datos de demostración.

## Variables de entorno

La raíz incluye `.env.example` con `APP_ENV` y `FRONTEND_ORIGINS`. El frontend tiene su propio `frontend/.env.example` con `VITE_API_URL`. No hay credenciales reales ni servicios de pago configurados.

## Limitaciones conocidas

- **Sin autenticación.** La sesión se guarda en `localStorage` y se identifica por el ID de la cuenta. Cualquiera que conozca un ID puede abrir esa cuenta. No es un mecanismo seguro.
- **Persistencia en memoria.** Al reiniciar el backend se pierden usuarios, eventos, reservas, reseñas, favoritos y movimientos.
- **Imágenes por URL.** No hay carga de archivos ni almacenamiento S3. Las imágenes de demostración son SVG locales.
- **Sin pagos.** Una reserva nace confirmada; no existe cobro, reembolso ni conciliación. Las ventas se muestran como pendientes de cobro.
- **Cupos no atómicos fuera de un proceso.** El backend usa un bloqueo en memoria; no soporta varias instancias.
- **Funcionalidades no disponibles.** Hospedaje, transporte, vinculaciones entre empresas, seguimiento entre perfiles, catálogo geográfico remoto, conversión de monedas, edición o despublicación de eventos y administración de empresas no tienen endpoints en esta versión. No se muestran como operativas.
- **Correo y datos privados.** El registro devuelve una vista filtrada y el perfil público no expone documento ni dirección. Aun así, el prototipo no debe usarse con datos personales reales.

El detalle actualizado está en [docs/STATUS.md](docs/STATUS.md). Las decisiones de diseño están en [DESIGN.md](DESIGN.md).

## Arquitectura objetivo

La dirección acordada es serverless en AWS, no una base de datos relacional autoalojada:

1. API Gateway y AWS Lambda.
2. DynamoDB como base de datos principal.
3. Cognito para identidad y sesiones.
4. Roles y autorización real para clientes, empresas y administradores.
5. Reservas atómicas con control de concurrencia e idempotencia.
6. Cancelaciones consistentes y control de disponibilidad.
7. Lista de espera (Waitlist).
8. Panel administrativo.
9. Notificaciones desacopladas con SNS/SQS y, cuando corresponda, SES.
10. Observabilidad con CloudWatch, métricas y alarmas.
11. Infraestructura como código con AWS SAM y CI/CD con GitHub Actions y OIDC.

Nada de esto está implementado todavía. **No se propone PostgreSQL**: DynamoDB sigue siendo la decisión arquitectónica para este producto. El orden y el detalle están en [docs/ROADMAP.md](docs/ROADMAP.md) y [infrastructure/ARCHITECTURE.md](infrastructure/ARCHITECTURE.md).

## Documentación

- [Producto](PRODUCT.md)
- [Diseño](DESIGN.md)
- [Estado del proyecto](docs/STATUS.md)
- [Tareas siguientes](docs/ROADMAP.md)
- [Flujo de trabajo con Git](docs/GIT_WORKFLOW.md)
- [Frontend](docs/FRONTEND.md)
- [Backend](backend/README.md)
- [Frontend README](frontend/README.md)
- [Arquitectura actual y objetivo](infrastructure/ARCHITECTURE.md)

## Contribución

La rama principal es `main`. Cada tarea va en una rama propia y se integra mediante Pull Request. Los commits siguen el formato `tipo(alcance): Nombre Apellido - descripción`. No se hace push ni merge sin autorización.
