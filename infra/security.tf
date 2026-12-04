# Application server firewall
resource "aws_security_group" "backend" {
  name        = "cloud-research-assistant-sg"
  description = "Network access for the research paper assistant"
  vpc_id      = aws_vpc.main.id

  tags = {
    Name = "cloud-research-assistant-sg"
  }
}

# Allow outbound connections to external services
resource "aws_vpc_security_group_egress_rule" "outbound" {
  security_group_id = aws_security_group.backend.id
  description       = "Allow outbound internet access"

  cidr_ipv4   = "0.0.0.0/0"
  ip_protocol = "-1"
}

variable "demo_allowed_cidr" {
  description = "Temporary public IPv4 CIDR for team testing"
  type        = string
  default     = null
}

resource "aws_vpc_security_group_ingress_rule" "demo_http" {
  count             = var.demo_allowed_cidr == null ? 0 : 1
  security_group_id = aws_security_group.backend.id
  description       = "Temporary HTTP access for team testing"
  cidr_ipv4         = var.demo_allowed_cidr
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
}
