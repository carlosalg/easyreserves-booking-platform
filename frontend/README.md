# Frontend de EasyReserves

Aplicación web construida con React, Vite y TypeScript. Consume la API FastAPI real; no usa `localStorage` como base de datos de negocio. En local usa el proveedor de identidades de desarrollo; en staging y producción usa Cognito con OAuth Authorization Code + PKCE. La identidad y los permisos se validan en el backend.

## Ejecución

El proyecto usa **pnpm**. Desde la raíz del repositorio:

```bash
pnpm --dir frontend install
cp frontend/.env.local.example frontend/.env
pnpm dev
```

`pnpm dev` inicia la API y este frontend juntos. La aplicación queda en `http://127.0.0.1:5173` y requiere el backend en `http://127.0.0.1:8000` o la URL indicada en `VITE_API_URL`. En local no necesitas Cognito: `/ingresar` muestra las identidades de desarrollo. Para staging o producción copia el ejemplo correspondiente y completa `VITE_COGNITO_*`.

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
├── tests/                   E2E y pruebas unitarias locales
├── .env.example
├── package.json
├── pnpm-lock.yaml
├── tsconfig*.json
└── vite.config.ts
```

## Capa de API

- `src/lib/api.ts` es el único lugar que llama a `fetch`. Configura `VITE_API_URL`, adjunta el token local o el access token de Cognito en `Authorization` y el ID token en `X-Cognito-Id-Token` solo en `POST /auth/profile`, reintenta una vez tras un `401` con refresh, interpreta errores de FastAPI y devuelve tipos.
- `src/lib/auth-config.ts` selecciona `local` o `cognito` y bloquea la combinación local fuera de `VITE_APP_ENV=local`.
- `src/lib/local-auth.ts` guarda el token local en `sessionStorage`.
- `src/lib/cognito.ts` implementa el flujo OAuth con PKCE, el callback, la renovación y el cierre de sesión contra el Hosted UI.
- `src/lib/types.ts` refleja los contratos reales del backend. No se inventan campos.
- `src/lib/errors.ts` convierte `detail` de FastAPI en mensajes y errores por campo.
- `src/hooks/` agrupa las consultas y mutaciones por dominio. TanStack Query evita llamadas duplicadas e invalida las listas afectadas después de reservar, cancelar, confirmar asistencia, registrar un gasto o publicar una reseña.
- Los componentes no implementan HTTP. Solo consumen hooks.

### Endpoints usados

| Método | Ruta | Uso |
|---|---|---|
| GET | `/health` | Comprobación de disponibilidad |
| GET | `/auth/me` | Perfil local del usuario autenticado |
| POST | `/auth/profile` | Completar el perfil; rol y correo salen del token |
| GET | `/auth/local/identities` | Identidades locales (solo desarrollo) |
| POST | `/auth/local/login` | Token local (solo desarrollo) |
| GET | `/users/{id}` | Cuenta propia o administración |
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

`src/state/session.tsx` mantiene el perfil local y el estado de autenticación. El proveedor se elige con `VITE_AUTH_PROVIDER`:

### Local

- `/ingresar` muestra las identidades `client`, `company` y `admin`.
- El backend emite un JWT HS256 con rol y sujeto; el frontend lo guarda en `sessionStorage`.
- El token se envía como `Bearer`; la API valida firma, emisor, audiencia, expiración y rol.
- El cierre de sesión borra el token local. No hay refresh.
- El selector no se muestra si `VITE_APP_ENV` no es `local`.

### Cognito

- El botón de acceso redirige al Hosted UI con PKCE.
- «Continuar con Google» aparece solo con `VITE_COGNITO_GOOGLE_ENABLED=true` y agrega `identity_provider=Google` al authorize de Cognito. No hay SDK ni callback directo de Google.
- El callback intercambia el código por tokens y llama a `GET /auth/me`.
- Si el usuario aún no tiene perfil local, se muestra `/completar-perfil` y se envía `POST /auth/profile`.
- El access token se envía en `Authorization` y el ID token en `X-Cognito-Id-Token` solo en `POST /auth/profile`; los tokens viven en memoria y el refresh token en `sessionStorage`. El `nonce` OAuth se guarda con el `state` y se valida contra el ID token antes de guardar la sesión.
- Las mutaciones críticas envían `Idempotency-Key`. `useIdempotencyKey` conserva la clave por acción y la reutiliza en reintentos; no se guarda en `localStorage`.
- Las acciones de cancelar y marcar asistencia usan `can_cancel`/`can_attend` del backend. La cancelación permite un motivo opcional y no se ofrece fuera de la política.
- La creación de eventos solicita `starts_at`, `ends_at` y una zona IANA; las fechas se muestran en la zona del evento. Los eventos sin finalización real se muestran como no definidos.
- Las notificaciones no tienen interfaz propia; se consultan y procesan con el comando local del backend.
- `ApiError` conserva el `X-Correlation-ID` de respuestas fallidas para diagnóstico. No se muestra automáticamente ni se añaden paneles de monitoreo.
- Un `401` intenta un refresh; si falla, limpia la sesión. Un `403` se muestra como falta de permisos.
- `localStorage` no se usa para decidir identidad ni permisos. El backend siempre vuelve a validar el token.

El detalle de variables, validación, identidades y configuración manual está en [docs/AUTH.md](../docs/AUTH.md) y [docs/ENVIRONMENTS.md](../docs/ENVIRONMENTS.md).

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
| `/ingresar` | Selector local o acceso con Cognito |
| `/auth/callback` | Intercambio del código OAuth (solo Cognito) |
| `/completar-perfil` | Perfil local para una cuenta de Cognito sin perfil |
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

`tests/e2e-auth-local.js` cubre el selector local, los tres roles, el uso del token y la protección de rutas. Es el comando `test` actual. No hay una suite E2E general adaptada al contrato actual. `tests/oidc-nonce.test.mts` y `tests/auth-request.test.mts` son pruebas unitarias locales de la validación de `nonce` y de la política de cabeceras; se ejecutan con `test:unit` sin Cognito y requieren Node.js 22.6 o superior por `--experimental-strip-types`.

## Limitaciones

- El acceso local no existe en staging ni producción; allí se exige Cognito configurado.
- El refresh token de Cognito se guarda en `sessionStorage`. Un BFF con cookies `HttpOnly` queda pendiente.
- En local, los datos del backend persisten en SQLite; en AWS se usa DynamoDB.
- No hay subida de imágenes; el formulario acepta una URL.
- No hay edición ni despublicación de eventos.
- No están implementados hospedaje, transporte, vinculaciones, seguimiento, catálogo geográfico remoto, conversión de monedas ni administración de empresas.
- El build no incluye un servidor de producción; debe servirse con fallback SPA.
