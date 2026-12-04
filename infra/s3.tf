# S3 bucket for research paper PDF storage
resource "aws_s3_bucket" "papers" {
  bucket_prefix = "cloud-research-papers-"
  force_destroy = false
}

# Block all public access
resource "aws_s3_bucket_public_access_block" "papers" {
  bucket = aws_s3_bucket.papers.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Enable server-side encryption
resource "aws_s3_bucket_server_side_encryption_configuration" "papers" {
  bucket = aws_s3_bucket.papers.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# Output the bucket name for backend integration
output "s3_bucket_name" {
  value = aws_s3_bucket.papers.id
}