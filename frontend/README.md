# Frontend de EasyReserves

Aplicación web construida con React, Vite y TypeScript. Consume la API FastAPI real; no usa `localStorage` como base de datos de negocio. La única información persistida en el navegador es la sesión local.

## Ejecución

El proyecto usa **pnpm**. Desde la raíz del repositorio:

```bash
pnpm --dir frontend install
cp frontend/.env.example frontend/.env
pnpm dev
```

`pnpm dev` inicia la API y este frontend juntos. La aplicación queda en `http://127.0.0.1:5173` y requiere el backend en `http://127.0.0.1:8000` o la URL indicada en `VITE_API_URL`.

Para trabajar solo en el frontend:

```bash
pnpm --dir frontend dev
```

Build de producción:

```bash
pnpm --dir frontend build
pnpm --dir frontend preview
```

El build genera `dist/`. Para servirlo con rutas profundas hace falta configurar el servidor estático con fallback a `index.html`; Vite ya lo hace en desarrollo y en `preview`.

## Estructura

```text
frontend/
├── src/
│   ├── components/
│   │   ├── booking/         panel de reserva y tiquete
│   │   ├── company/         tablas y bloques del panel empresarial
│   │   ├── events/          cartel, ficha, filtros y reseñas
│   │   ├── layout/          cabecera, pie, layout público y mesa de empresa
│   │   └── ui/              botones, campos, diálogo, estados, badges
│   ├── hooks/               consultas y mutaciones con TanStack Query
│   ├── lib/                 cliente HTTP, tipos, formato, validación y filtros
│   ├── pages/               rutas públicas y de empresa
│   ├── state/               sesión y notificaciones
│   ├── styles/              tokens, base, layout, controles, contenido y páginas
│   ├── App.tsx              rutas y providers
│   └── main.tsx             entrada y fuentes
├── public/
│   ├── posters/             carteles SVG de demostración
│   └── favicon.svg
├── tests/e2e-app.js         flujos de extremo a extremo
├── .env.example
├── package.json
├── pnpm-lock.yaml
├── tsconfig*.json
└── vite.config.ts
```

## Capa de API

- `src/lib/api.ts` es el único lugar que llama a `fetch`. Configura `VITE_API_URL`, serializa, interpreta errores de FastAPI y devuelve tipos.
- `src/lib/types.ts` refleja los contratos reales del backend. No se inventan campos.
- `src/lib/errors.ts` convierte `detail` de FastAPI en mensajes y errores por campo.
- `src/hooks/` agrupa las consultas y mutaciones por dominio. TanStack Query evita llamadas duplicadas e invalida las listas afectadas después de reservar, cancelar, confirmar asistencia, registrar un gasto o publicar una reseña.
- Los componentes no implementan HTTP. Solo consumen hooks.

### Endpoints usados

| Método | Ruta | Uso |
|---|---|---|
| GET | `/health` | Comprobación de disponibilidad |
| POST | `/users` | Registro de cliente o empresa |
| GET | `/users/{id}` | Recuperar una cuenta por identificador |
| PATCH | `/users/{id}` | Editar nombre, biografía, avatar, zona y actividad pública |
| GET | `/events` | Cartelera |
| GET | `/events/{id}` | Detalle del evento |
| POST | `/events` | Publicar evento |
| POST | `/events/{id}/bookings` | Reservar |
| POST | `/bookings/{id}/cancel` | Cancelar |
| GET | `/bookings/{id}/ticket` | Tiquete |
| GET | `/clients/{id}/bookings` | Reservas del cliente |
| GET | `/clients/{id}/favorites` | Favoritos |
| POST/DELETE | `/clients/{id}/favorites/{event_id}` | Guardar o quitar favorito |
| GET | `/clients/{id}/recommendations` | Recomendaciones |
| GET | `/companies/{id}/dashboard` | Resumen de empresa |
| GET | `/companies/{id}/bookings` | Reservas de la empresa |
| GET | `/companies/{id}/finance` | Movimientos y resultado |
| POST | `/companies/{id}/events/{event_id}/expenses` | Registrar gasto |
| POST | `/companies/{id}/bookings/{booking_id}/attendance` | Confirmar asistencia |
| GET | `/profiles/{id}` | Perfil público |
| GET | `/events/{id}/reviews` | Reseñas |
| POST | `/events/{id}/reviews` | Publicar reseña |

## Sesión

`src/state/session.tsx` guarda la cuenta en `localStorage` para mantener la sesión en el navegador. No hay contraseña, token ni autorización real. La pantalla «Ya tengo cuenta» permite pegar el identificador de una cuenta existente.

Esta decisión es deliberada mientras no exista Cognito o un sistema de autenticación: la interfaz no afirma que haya seguridad. Si se borra el almacenamiento del navegador, la sesión se pierde; el usuario puede recuperarla con su ID.

## Sistema de diseño

La dirección visual y las reglas están en [DESIGN.md](../DESIGN.md). Los tokens están en `src/styles/tokens.css`:

- Papel cálido, tinta, cobalto, bermellón y lima.
- Bricolage Grotesque para display, Archivo para interfaz e IBM Plex Mono para códigos y datos.
- Componentes de borde fino, esquinas de 2 px y jerarquía por escala tipográfica.
- Sin degradados decorativos, glassmorphism, tarjetas anidadas ni iconos emoji.

Los componentes compartidos viven en `src/components/ui/` y las piezas de dominio en `src/components/events/`, `src/components/booking/` y `src/components/company/`.

## Rutas

| Ruta | Experiencia |
|---|---|
| `/` | Portada y descubrimiento |
| `/eventos` | Cartelera con filtros |
| `/eventos/:eventId` | Detalle y reserva |
| `/ingresar` | Registro, recuperación por ID y sesión activa |
| `/panel` | Panel del cliente |
| `/perfil` | Perfil editable de la cuenta |
| `/perfiles/:userId` | Perfil público |
| `/tiquete/:bookingId` | Tiquete imprimible |
| `/empresa` | Resumen de operación |
| `/empresa/eventos` | Eventos de la empresa |
| `/empresa/eventos/nuevo` | Crear evento |
| `/empresa/eventos/:eventId` | Gestión de un evento |
| `/empresa/reservas` | Reservas y asistencia |
| `/empresa/finanzas` | Finanzas y gastos |
| `/empresa/perfil` | Perfil de la empresa |

## Pruebas

```bash
pnpm --dir frontend typecheck
pnpm --dir frontend build
```

E2E, con API y frontend en marcha:

```bash
pnpm --dir frontend/tests install
pnpm --dir frontend/tests exec playwright install chromium
APP_URL=http://127.0.0.1:5173 API_URL=http://127.0.0.1:8000 pnpm --dir frontend/tests test
```

La suite de `tests/e2e-app.js` cubre diez flujos y comprueba que no haya errores de página ni desbordamiento horizontal en móvil. Crea sus propios usuarios y eventos.

## Limitaciones

- No hay autenticación ni autorización real.
- Los datos del backend son efímeros.
- No hay subida de imágenes; el formulario acepta una URL.
- No hay edición ni despublicación de eventos.
- No están implementados hospedaje, transporte, vinculaciones, seguimiento, catálogo geográfico remoto, conversión de monedas ni administración de empresas.
- El build no incluye un servidor de producción; debe servirse con fallback SPA.
