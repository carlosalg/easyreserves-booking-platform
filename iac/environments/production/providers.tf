provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "EasyReserves"
      Environment = "production"
      ManagedBy   = "Terraform"
    }
  }
}
