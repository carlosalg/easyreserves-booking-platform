output "state_bucket_name" {
  value = module.state_backend.bucket_name
}

output "state_bucket_arn" {
  value = module.state_backend.bucket_arn
}

output "lock_table_name" {
  value = module.state_backend.lock_table_name
}

output "lock_table_arn" {
  value = module.state_backend.lock_table_arn
}
