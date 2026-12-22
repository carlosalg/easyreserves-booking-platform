provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project   = "EasyReserves"
      ManagedBy = "Terraform"
      Component = "terraform-state-bootstrap"
    }
  }
}
