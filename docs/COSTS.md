# Costos

Este documento es cualitativo. No se consultaron precios reales ni se creó
ningún recurso. Los importes dependen de región, tráfico, almacenamiento y
retención, y deben calcularse con la calculadora de AWS antes de producción.

## Clasificación

### Costos permanentes

- Bucket S3 de estado de Terraform: almacenamiento pequeño y versionado.
- Tabla DynamoDB de bloqueo de estado: modo bajo demanda, sin tráfico normal.
- Cognito User Pool: sin costo directo por el recurso; el costo depende de
  usuarios activos y operaciones según la región y el plan vigente.
- DynamoDB de negocio: `PAY_PER_REQUEST`; sin tráfico no hay costo de capacidad,
  pero el almacenamiento y PITR pueden generar costo.
- CloudWatch Logs: almacenamiento según retención.
- Cognito dominio Hosted UI: sin costo directo relevante.

### Costos por solicitud o uso

- API Gateway HTTP API: solicitudes.
- Lambda: invocaciones, duración y memoria.
- DynamoDB: lecturas/escrituras y almacenamiento.
- CloudWatch Logs: ingesta y almacenamiento.
- CloudWatch Metrics, si se habilita: métricas personalizadas.
- SES, si se habilita: correos enviados.
- S3/CloudFront del frontend, si se añade: almacenamiento, solicitudes y
  transferencia.

### Costos por transferencia

- Salida de API Gateway/Lambda hacia Internet.
- Descarga desde S3 o CloudFront si se añade.
- Tráfico entre servicios solo si se introducen VPC endpoints o recursos
  internos.

### Riesgos de costo

- Logs sin retención.
- PITR de DynamoDB sobre tablas grandes.
- Alarmas y métricas personalizadas en exceso.
- Recursos duplicados entre staging y producción con tráfico real.
- NAT Gateway, ALB, RDS, EC2 o VPC endpoints si se introducen sin necesidad.
- Buckets o tablas de staging que permanecen activos sin uso.

## Decisiones de bajo costo

- Serverless: no hay servidores permanentes.
- DynamoDB `PAY_PER_REQUEST`: no se aprovisiona capacidad.
- Sin VPC, NAT Gateway, ALB, RDS ni EC2.
- Sin SQS ni EventBridge en la arquitectura actual.
- Sin SES habilitado.
- Sin alarmas ni métricas CloudWatch personalizadas activas.
- Logs con retención configurable; 30 días por defecto.
- Estado Terraform en S3 + tabla de bloqueo, sin servicios adicionales.
- OIDC e IAM sin costo directo.
- No se creó ningún recurso.

## Estimación de escenarios

No se incluyen cifras porque no se consultó la calculadora de AWS. Antes de
producción se debe estimar:

1. solicitudes mensuales;
2. duración media y memoria de Lambda;
3. lecturas/escrituras DynamoDB;
4. tamaño de tabla y PITR;
5. GB de logs y retención;
6. correos SES, si se habilitan;
7. transferencia del frontend, si se añade S3/CloudFront.

## Control

- Presupuesto y alertas de facturación a nivel de cuenta.
- Etiquetas `Project`, `Environment`, `ManagedBy`.
- Revisión de `terraform plan` y change set de SAM antes de aplicar.
- Destruir recursos de staging cuando no se usen, respetando protección de
  eliminación y retención.
- No habilitar PITR/alarmas/logs extendidos sin una decisión explícita.
