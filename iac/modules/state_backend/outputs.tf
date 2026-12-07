output "bucket_name" {
  description = "Bucket de estado remoto."
  value       = aws_s3_bucket.state.bucket
}

output "bucket_arn" {
  description = "ARN del bucket de estado."
  value       = aws_s3_bucket.state.arn
}

output "lock_table_name" {
  description = "Tabla DynamoDB de bloqueo."
  value       = aws_dynamodb_table.lock.name
}

output "lock_table_arn" {
  description = "ARN de la tabla de bloqueo."
  value       = aws_dynamodb_table.lock.arn
}
