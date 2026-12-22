variable "aws_region" {
  description = "Región AWS donde se crean el bucket y la tabla de bloqueo."
  type        = string
}

variable "environment" {
  description = "Ambiente del estado. Usa staging o production."
  type        = string
  validation {
    condition     = contains(["shared", "staging", "production"], var.environment)
    error_message = "environment debe ser shared, staging o production."
  }
}

variable "state_bucket_name" {
  description = "Nombre globalmente único del bucket de estado."
  type        = string
}

variable "lock_table_name" {
  description = "Nombre único de la tabla DynamoDB de bloqueo."
  type        = string
}
