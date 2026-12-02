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
