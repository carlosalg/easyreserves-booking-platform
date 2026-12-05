# Flujo de trabajo con Git

## Repositorio

Remoto oficial: [carlosalg/easyreserves-booking-platform](https://github.com/carlosalg/easyreserves-booking-platform).

La rama principal es `main`. No se trabaja directamente sobre ella.

La rama `chore/project-foundation` se creó a partir de `origin/main` para incorporar el proyecto local sin perder el historial remoto. Antes de publicarla hay que revisar las diferencias con los archivos que ya existían en `main`.

## Ramas

Cada tarea importante usa una rama propia:

- `chore/...` para mantenimiento, configuración y base del proyecto.
- `fix/...` para corregir un error.
- `feat/...` para una funcionalidad.
- `refactor/...` para reorganizar sin cambiar el comportamiento esperado.
- `docs/...` para documentación.
- `test/...` para pruebas.
- `ci/...` para integración continua.
- `perf/...` para rendimiento.
- `build/...` para dependencias y construcción.

La rama parte de `main` actualizado. No se crean todas las ramas por adelantado.

## Commits

Formato obligatorio:

```text
tipo(alcance): Nombre Apellido - descripción del cambio
```

Ejemplos:

```text
feat(bookings): Emilson Oviedo - implementar flujo de reservas
fix(bookings): Carlos Pérez - corregir validación de disponibilidad
refactor(backend): Emilson Oviedo - separar rutas y servicios
docs(readme): Carlos Pérez - actualizar instrucciones de instalación
```

Reglas:

- Usar el nombre y apellido real de quien hace el cambio.
- No inventar la identidad ni atribuirse trabajo ajeno.
- Descripciones breves, claras y en español.
- Un commit por cambio coherente.
- No mezclar funcionalidades sin relación.

La identidad se configura en el repositorio local:

```bash
git config user.name "Nombre Apellido"
git config user.email "correo@ejemplo.com"
```

Los metadatos de autoría de Git y el nombre del mensaje deben coincidir con la persona que realiza el cambio.

## Flujo de un cambio

1. Actualizar `main`.
2. Crear la rama desde `main`.
3. Implementar el cambio.
4. Revisar `git diff` y los archivos sin seguimiento.
5. Ejecutar las comprobaciones que correspondan.
6. Crear commits con el formato acordado.
7. Subir la rama.
8. Abrir un Pull Request.
9. Revisar y aprobar.
10. Integrar a `main`.

No se hace push ni merge sin autorización expresa.

## Conflictos

Si hay un conflicto, no se resuelve descartando automáticamente los cambios de otra persona. Hay que revisar ambas versiones, entender el cambio y acordar la resolución.

No se reescribe el historial de `main` ni se usa `push --force` sobre ramas compartidas.

## Archivos privados

Las configuraciones personales del entorno de desarrollo están excluidas en `.gitignore`. Antes de cada commit hay que comprobar que no estén en el índice:

```bash
git status --short
git diff --cached --name-only
```

No se publican credenciales, `.env` reales, claves de AWS ni datos personales.

## Publicación

Antes de subir la rama se revisa:

- Que la rama parte de la versión correcta de `main`.
- Que no hay secretos ni archivos privados.
- Que los commits tienen el formato acordado.
- Que las pruebas básicas pasan.
- Que la documentación refleja el estado real.

La publicación y el Pull Request se realizan únicamente después de la autorización del responsable del proyecto.
