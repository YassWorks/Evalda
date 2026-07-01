// Base AMI for all Evalda MLOps challenge VMs.
// Bakes the shared tooling + every safety/hardening measure once; per-challenge
// images (e.g. serve-sla) build *on top* of this via source_ami_filter.
// Build occasionally (only when base contents change): `packer build base.pkr.hcl`.

packer {
  required_plugins {
    amazon = {
      source  = "github.com/hashicorp/amazon"
      version = "~> 1"
    }
    ansible = {
      source  = "github.com/hashicorp/ansible"
      version = "~> 1"
    }
  }
}

variable "region" {
  type    = string
  default = "eu-north-1"
}

variable "manifest_name" {
  type    = string
  default = "manifest.json" // per-account manifest filename; generate-AMIs.sh overrides it
}

variable "instance_type" {
  type    = string
  default = "m7i-flex.large" // builder only (free-tier eligible); deploy size set in Terraform
}

locals {
  ami_name = "evalda-base-${formatdate("YYYYMMDD-hhmmss", timestamp())}"
}

source "amazon-ebs" "base" {
  region        = var.region
  instance_type = var.instance_type
  ami_name      = local.ami_name
  ssh_username  = "ubuntu"

  // Ubuntu 22.04 LTS (jammy), official Canonical owner.
  source_ami_filter {
    filters = {
      name                = "ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"
      virtualization-type = "hvm"
      root-device-type    = "ebs"
    }
    owners      = ["099720109477"]
    most_recent = true
  }

  // Force IMDSv2 on the *builder* too (good hygiene; deploy enforces it again).
  imds_support = "v2.0"

  tags = {
    Project   = "evalda"
    Component = "mlops"
    Role      = "base"
    ManagedBy = "packer"
    BaseOS    = "ubuntu-22.04"
  }
}

build {
  name    = "evalda-base"
  sources = ["source.amazon-ebs.base"]

  provisioner "ansible" {
    playbook_file = "${path.root}/ansible/playbook.yaml"
    use_proxy     = false
  }

  // The handoff: record the new AMI id so downstream tooling discovers "latest".
  post-processor "manifest" {
    output     = "${path.root}/${var.manifest_name}"
    strip_path = true
  }
}
