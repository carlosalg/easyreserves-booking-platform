variable "project" {
  description = "Nombre del proyecto usado en etiquetas."
  type        = string
  default     = "EasyReserves"
}

variable "environment" {
  description = "Ambiente propietario del estado (staging o production)."
  type        = string
  validation {
    condition     = contains(["shared", "staging", "production"], var.environment)
    error_message = "environment debe ser shared, staging o production."
  }
}

variable "bucket_name" {
  description = "Nombre globalmente único del bucket de estado remoto."
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", var.bucket_name))
    error_message = "bucket_name debe ser un nombre S3 válido."
  }
}

variable "lock_table_name" {
  description = "Nombre de la tabla DynamoDB usada por el bloqueo de estado."
  type        = string
  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]{3,255}$", var.lock_table_name))
    error_message = "lock_table_name no es válido."
  }
}

variable "tags" {
  description = "Etiquetas adicionales para los recursos de estado."
  type        = map(string)
  default     = {}
}
