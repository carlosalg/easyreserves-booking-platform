# Despliegue

> **Documento de preparación.** Ninguno de estos comandos se ejecutó.
> No hay recursos AWS, estado remoto, roles OIDC ni despliegues.
> La automatización de CI/CD está en `.github/workflows/ci.yml` y
> `.github/workflows/app-deploy.yml`; este último es manual y está deshabilitado
> por defecto. Ver [CI_CD.md](CI_CD.md).

## Prerrequisitos

- Cuenta AWS y región elegidas.
- Permisos humanos para bootstrap de estado y OIDC.
- Bucket de estado con nombre globalmente único.
- Repositorio GitHub y environments `staging` y `production`.
- AWS CLI, Terraform 1.9.x y SAM CLI en la estación de despliegue.
- Perfil AWS con permisos temporales; nunca access keys en el repositorio.

## 1. Bootstrap del estado

Revisar `iac/bootstrap/state/terraform.tfvars.example`, copiarlo a un archivo
local **no versionado** y completar:

- región;
- nombre del bucket;
- tabla de bloqueo.

El stack usa estado local deliberadamente porque el bucket aún no existe. Debe
revisarse y ejecutarse una sola vez por cuenta/región.

Después del bootstrap:

- guardar el nombre del bucket y la tabla en un lugar seguro;
- completar `backend.hcl` de cada stack;
- no versionar `.tfvars` reales ni el estado local.

## 2. Backend remoto

Cada stack contiene `backend "s3" {}`. El archivo `backend.hcl.example` muestra
la configuración parcial:

```text
easyreserves/shared/oidc/terraform.tfstate
easyreserves/staging/terraform.tfstate
easyreserves/production/terraform.tfstate
```

Los estados comparten bucket y tabla de bloqueo, pero tienen claves
independientes. No se usan workspaces.

## 3. OIDC compartido

Aplicar `iac/shared/oidc` antes que los roles de ambiente. Verificar el
thumbprint de GitHub con la documentación vigente antes de aplicar.

El proveedor OIDC es único por cuenta. Los roles de staging y producción lo
consumen mediante un data source.

## 4. Roles de GitHub Actions

Aplicar:

```text
iac/environments/staging
iac/environments/production
```

Los roles tienen trust restringido a:

```text
repo:<owner>/<repo>:environment:<staging|production>
```

Todavía no tienen políticas. Antes de desplegar deben definirse:

- permisos de CloudFormation y SAM;
- `iam:PassRole` limitado;
- permisos de Lambda, API Gateway, DynamoDB, Cognito y CloudWatch Logs;
- separación entre plan y apply;
- GitHub Environment con revisores para producción.

No se crean access keys ni secretos de larga duración.

## 5. SAM por ambiente

Cada ambiente tiene su propio stack:

```text
easyreserves-staging
easyreserves-production
```

Parámetros mínimos:

- `AppEnvironment`;
- `FrontendOrigin`;
- `CognitoCallbackUrl`;
- `CognitoLogoutUrl`;
- `CognitoDomainPrefix` único;
- `LogRetentionInDays`;
- `CognitoDeletionProtection`;
- `GoogleClientId` y `GoogleClientSecret` (opcionales y conjuntos; habilitan el IdP Google).

El dominio de Cognito y los nombres de tabla/Lambda incluyen el ambiente.

Antes de desplegar:

- revisar el cambio de CORS;
- confirmar el User Pool y las URLs;
- confirmar el nombre de la tabla;
- revisar retención de logs;
- revisar que `CLOUDWATCH_ENABLED=false` o que existan permisos si se habilita;
- confirmar que SES/SQS no se están usando.
- si Google está habilitado, confirmar que el OAuth client de Google tiene como redirect URI `https://<CognitoDomainPrefix>.auth.<region>.amazoncognito.com/oauth2/idpresponse` y que el frontend usa el `UserPoolClientId` de salida.

## 6. Verificación posterior

Cuando exista un despliegue real:

- `/health/live`;
- `/health/ready`;
- `GET /health`;
- logs con `X-Correlation-ID`;
- tablas/DynamoDB con PITR y protección;
- Cognito con grupos;
- CORS del origen correcto;
- ausencia de permisos no usados.

No se debe declarar éxito solo porque una plantilla compile.

## 7. Rollback y eliminación

- SAM: usar change sets y rollback de CloudFormation; no borrar la tabla sin
  exportar/verificar datos.
- Terraform: revisar `plan` y `destroy`; el bucket y la tabla de estado tienen
  `prevent_destroy`.
- Cognito: la protección de eliminación debe desactivarse explícitamente antes
  de borrar el User Pool.
- DynamoDB: la protección de eliminación debe desactivarse explícitamente.
- Logs: definir retención antes de producción; no retener indefinidamente.
- OIDC: eliminar roles y proveedor después de revocar los workflows.

## 8. Secretos

- No hay secretos en el repositorio.
- El frontend no recibe secretos.
- Las credenciales de AWS se obtienen por OIDC; los roles todavía no tienen políticas.
- SES, si se habilita, requiere identidad verificada y configuración externa.
- Google requiere un OAuth Client ID y un Client Secret. Se configuran como secretos del GitHub Environment (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`); el workflow los pasa a SAM como `GoogleClientId` y `GoogleClientSecret`. El secreto usa `NoEcho` y no se escribe en el repositorio, `.env` ni `.tfvars`.
- Cualquier secreto futuro debe ir a Secrets Manager o SSM, nunca a
  `template.yaml`, `.tfvars` o `.env` versionados.

## 9. Workflow manual

El workflow `app-deploy.yml`:

- solo se ejecuta con `workflow_dispatch`;
- tiene `deploy` booleano con valor predeterminado `false`;
- reutiliza `ci.yml` antes del despliegue;
- usa el environment de GitHub seleccionado;
- asume el rol mediante OIDC;
- exige un bucket de artefactos existente;
- no crea frontend hosting.

Production debe protegerse con revisores del GitHub Environment. Un valor
`deploy=true` no sustituye esa aprobación.

## 10. Estado de ejecución

No se ha ejecutado ningún despliegue ni llamada AWS. El backend remoto de
Terraform no está inicializado. La configuración descrita en este documento es
una preparación, no una validación de despliegue.
