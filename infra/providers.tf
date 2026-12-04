provider "aws" {
  region  = "us-east-2"
  profile = "cloud-final"

  default_tags {
    tags = {
      Project     = "cloud-research-paper-assistant"
      Environment = "dev"
      ManagedBy   = "Terraform"
    }
  }
}