module "state_backend" {
  source = "../../modules/state_backend"

  environment     = var.environment
  bucket_name     = var.state_bucket_name
  lock_table_name = var.lock_table_name
}
