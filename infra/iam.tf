# EC2 trust relationship
resource "aws_iam_role" "backend" {
  name = "cloud-research-assistant-ec2-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = "ec2.amazonaws.com"
        }
        Action = "sts:AssumeRole"
      }
    ]
  })
}

# Least-privilege S3 access
resource "aws_iam_policy" "backend_s3" {
  name        = "cloud-research-assistant-s3-policy"
  description = "Allow backend to upload and read research papers"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:GetObject"
        ]
        Resource = "${aws_s3_bucket.papers.arn}/uploads/*"
      }
    ]
  })
}

# Attach permissions to the role
resource "aws_iam_role_policy_attachment" "backend_s3" {
  role       = aws_iam_role.backend.name
  policy_arn = aws_iam_policy.backend_s3.arn
}

# Expose the role to EC2
resource "aws_iam_instance_profile" "backend" {
  name = "cloud-research-assistant-instance-profile"
  role = aws_iam_role.backend.name
}

# Secure remote management through AWS Systems Manager
resource "aws_iam_role_policy_attachment" "backend_ssm" {
  role       = aws_iam_role.backend.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# Read-only access to deployment archives
resource "aws_iam_role_policy" "backend_deployment" {
  name = "cloud-research-assistant-deployment"
  role = aws_iam_role.backend.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = ["s3:GetObject"]
      Resource = [
        "${aws_s3_bucket.papers.arn}/deployment/cloud-backend.tar.gz",
        "${aws_s3_bucket.papers.arn}/deployment/cloud-frontend.tar.gz"
      ]
    }]
  })
}

# Allow EC2 to retrieve the Gemini API key
resource "aws_iam_role_policy" "backend_gemini_secret" {
  name = "cloud-research-assistant-gemini-secret"
  role = aws_iam_role.backend.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["ssm:GetParameter"]
      Resource = "arn:aws:ssm:us-east-2:${data.aws_caller_identity.current.account_id}:parameter/cloud-research-paper-assistant/gemini-api-key"
    }]
  })
}