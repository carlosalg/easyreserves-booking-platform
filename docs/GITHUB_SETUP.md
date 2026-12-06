# Configuración manual de GitHub

Esta configuración no se aplicó. No se modificó el repositorio remoto ni la API
de GitHub.

## 1. Branch protection de `main`

Configurar en **Settings → Branches → Branch protection rules**:

- Require a pull request before merging.
- Require approvals: al menos 1.
- Dismiss stale pull request approvals when new commits are pushed.
- Require status checks to pass before merging:
  - `Backend checks`
  - `Frontend checks`
  - `Terraform iac/...` (los cuatro roots)
  - `SAM static validation`
  - `Dependency review` (si el plan lo permite)
- Require branches to be up to date before merging.
- Restrict force pushes.
- Restrict deletions.
- No permitir bypass salvo administradores justificados.
- Require conversation resolution.

No aplicar reglas a ramas de trabajo personales si impiden el flujo acordado.

## 2. Environments

Crear dos GitHub Environments:

- `staging`
- `production`

### Staging

- Deployment branches: `main` únicamente.
- Reviewers: opcional, recomendado para releases.
- No secrets de AWS.
- Variables descritas abajo.
- Secretos opcionales de Google descritos en la sección 3.1.

### Production

- Deployment branches: `main` únicamente.
- Required reviewers: al menos una persona autorizada.
- Prevent self-review: activado si el equipo lo permite.
- Wait timer: opcional.
- Environment secrets: ninguno de AWS; la autenticación es OIDC. Opcionalmente `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` si se habilita Google.
- No permitir deployments desde ramas no protegidas.

La aprobación de production debe ser una protección del Environment, no una
variable `if` del workflow.

## 3. Variables no sensibles

Configurar por environment o repositorio, nunca como secretos de AWS:

| Variable | Uso |
|---|---|
| `AWS_REGION` | Región del rol y los recursos |
| `AWS_DEPLOY_ROLE_ARN` | ARN del rol OIDC del ambiente |
| `SAM_ARTIFACT_BUCKET` | Bucket existente para artefactos SAM |
| `FRONTEND_ORIGIN` | Origen CORS |
| `COGNITO_CALLBACK_URL` | Callback del App Client |
| `COGNITO_LOGOUT_URL` | Logout del Hosted UI |
| `COGNITO_DOMAIN_PREFIX` | Prefijo único del dominio |
| `LOG_RETENTION_IN_DAYS` | 7, 14, 30, 90 o 365 |
| `COGNITO_DELETION_PROTECTION` | `ACTIVE` o `INACTIVE` |

Los valores de staging y production deben ser distintos. No copiar el User Pool
ni el bucket de un ambiente a otro.

### 3.1 Secretos opcionales de Google

Solo si se habilita «Continuar con Google»:

| Secreto | Uso |
|---|---|
| `GOOGLE_CLIENT_ID` | Client ID del OAuth client Web de Google Cloud |
| `GOOGLE_CLIENT_SECRET` | Client Secret del mismo OAuth client |

Se configuran como **environment secrets** de staging y production, nunca en el
repositorio, `.env` versionado ni variables Terraform. El workflow solo los pasa
a SAM si ambos existen; si falta uno, el despliegue falla antes de ejecutar SAM.
El Client Secret se pasa al parámetro SAM `GoogleClientSecret`, que usa
`NoEcho`. No se imprimen en logs.

## 4. OIDC

1. Verificar que el proveedor OIDC de GitHub existe en la cuenta.
2. Verificar el thumbprint antes de aplicar Terraform.
3. Crear/aplicar los roles de `iac/environments/staging` y
   `iac/environments/production`.
4. Confirmar que el trust usa:
   - `aud = sts.amazonaws.com`;
   - `sub = repo:<owner>/<repo>:environment:<staging|production>`.
5. Adjuntar las políticas de mínimo privilegio, no `AdministratorAccess`.
6. Guardar el ARN del rol en `AWS_DEPLOY_ROLE_ARN` del environment.

No crear access keys. No guardar credenciales en GitHub Secrets.

## 5. Bucket de artefactos SAM

El workflow **no crea** el bucket. Antes de habilitar un despliegue:

- crear un bucket S3 privado, versionado y cifrado;
- aplicar bloqueo de acceso público;
- limitar el rol de deploy a ese bucket;
- definir `SAM_ARTIFACT_BUCKET`;
- definir lifecycle para artefactos antiguos.

No usar `sam deploy --resolve-s3` en el flujo controlado si eso crea un bucket
implícito no autorizado.

## 6. Dependencias y seguridad

- Activar Dependabot alerts.
- Activar Dependabot security updates.
- Activar secret scanning y push protection si el plan lo permite.
- Activar dependency graph.
- Revisar los PR de Dependabot; no hacer merge automático.
- Mantener `.terraform.lock.hcl` cuando se genere.
- Revisar actualizaciones de GitHub Actions y fijar SHA si el equipo lo adopta.

## 7. Verificación posterior

Cuando exista autorización para ejecutar CI:

1. Abrir un pull request de prueba.
2. Confirmar que los jobs aparecen y pasan.
3. Confirmar que dependency review no requiere secretos.
4. Ejecutar `workflow_dispatch` de deploy con `deploy=false` y verificar que no
   se ejecuta el job de despliegue.
5. Ejecutar con `deploy=false` en production y verificar que no hay aprobación
   ni despliegue.
6. Solo con autorización explícita, ejecutar `deploy=true` en
   staging.
7. Revisar el change set de SAM y los logs.
8. Production debe quedar bloqueado hasta aprobación manual.

## 8. Estado actual

- No se creó ningún Environment.
- No se configuraron revisores.
- No se aplicaron branch protections.
- No se crearon roles OIDC reales.
- No se creó el bucket de artefactos.
- No se ejecutó ningún workflow.
- No se modificó el repositorio remoto.
