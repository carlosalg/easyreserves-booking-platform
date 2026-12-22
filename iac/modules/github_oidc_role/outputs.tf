output "role_arn" {
  description = "ARN del rol de GitHub Actions."
  value       = aws_iam_role.this.arn
}

output "role_name" {
  description = "Nombre del rol."
  value       = aws_iam_role.this.name
}
