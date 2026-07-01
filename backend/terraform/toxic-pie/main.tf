# One toxic-pie VM for one team. The Python orchestrator runs this per team with an
# isolated state file, so creating/destroying one VM never disturbs another.
#
# Safety baked into the AMI (nftables IMDS+VPC deny, AI blocklist). Safety enforced
# here: IMDSv2 hop-limit 1, NO instance role (nothing to steal), graded port locked
# to the backend's egress IP, SSH key-only (per-VM keypair isolates teams).

terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5"
    }
  }
}

provider "aws" {
  region = var.region
}

locals {
  name = "evalda-toxic-pie-${var.team_id}"
  tags = {
    Project   = "evalda"
    Component = "mlops"
    Challenge = "toxic-pie"
    TeamId    = var.team_id
    ManagedBy = "terraform"
    TTLHours  = tostring(var.ttl_hours)
  }
}

resource "aws_key_pair" "team" {
  key_name   = local.name
  public_key = var.public_key
  tags       = local.tags
}

resource "aws_security_group" "vm" {
  name        = local.name
  description = "toxic-pie VM for team ${var.team_id}"
  vpc_id      = var.vpc_id

  ingress {
    description = "SSH from the participant only"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.participant_cidr]
  }

  ingress {
    description = "Graded port (participant reverse proxy), reachable only from the backend egress IP (cross-account: over the public IP, no shared private network)"
    from_port   = var.serve_port
    to_port     = var.serve_port
    protocol    = "tcp"
    cidr_blocks = [var.backend_cidr]
  }

  # Egress open at the SG layer; the host nftables ruleset does the surgical deny
  # (IMDS + VPC-internal) that a Security Group cannot express.
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = local.tags
}

resource "aws_instance" "vm" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.subnet_id
  key_name                    = aws_key_pair.team.key_name
  vpc_security_group_ids      = [aws_security_group.vm.id]
  associate_public_ip_address = true

  # No iam_instance_profile on purpose: no credentials on the box to exfiltrate.

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required" # IMDSv2 only
    http_put_response_hop_limit = 1          # blocks container/proxy pivots to IMDS
  }

  root_block_device {
    volume_size = 30
    volume_type = "gp3"
    encrypted   = true
  }

  tags = merge(local.tags, { Name = local.name })
}
