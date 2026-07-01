// toxic-pie challenge AMI. Layers ONLY challenge content on top of the shared
// evalda-base AMI (tooling + safety live there). Build after the base image:
//   `packer build toxic-pie.pkr.hcl`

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
  default = "m7i-flex.large" // free-tier eligible; heavy enough for the venv pre-bake
}

locals {
  ami_name = "evalda-toxic-pie-${formatdate("YYYYMMDD-hhmmss", timestamp())}"
}

source "amazon-ebs" "toxic_pie" {
  region        = var.region
  instance_type = var.instance_type
  ami_name      = local.ami_name
  ssh_username  = "ubuntu"

  // Build on the latest self-owned base AMI (the shared safety/tooling layer).
  source_ami_filter {
    filters = {
      name                = "evalda-base-*"
      virtualization-type = "hvm"
      root-device-type    = "ebs"
    }
    owners      = ["self"]
    most_recent = true
  }

  imds_support = "v2.0"

  // Airflow + the ML venv (sklearn/scipy/...) exceed Ubuntu's default 8 GB root.
  // Grow the builder root to 30 GB; cloud-init resizes the fs on boot. This also sets
  // the baked AMI's root size, matching the Terraform deploy.
  launch_block_device_mappings {
    device_name           = "/dev/sda1"
    volume_size           = 30
    volume_type           = "gp3"
    delete_on_termination = true
  }

  tags = {
    Project   = "evalda"
    Component = "mlops"
    Role      = "challenge"
    Challenge = "toxic-pie"
    ManagedBy = "packer"
  }
}

build {
  name    = "evalda-toxic-pie"
  sources = ["source.amazon-ebs.toxic_pie"]

  // Hand the full participant package to the builder (brief + contracts + repo),
  // then let ansible assemble it under ~/challenge, install Airflow, and bring up the
  // services so the participant boots straight into a running stack.
  provisioner "file" {
    source      = "${path.root}/repo"
    destination = "/tmp/repo"
  }

  provisioner "file" {
    source      = "${path.root}/contracts"
    destination = "/tmp/contracts"
  }

  provisioner "file" {
    source      = "${path.root}/README.md"
    destination = "/tmp/challenge-README.md"
  }

  provisioner "ansible" {
    playbook_file = "${path.root}/ansible/playbook.yaml"
    use_proxy     = false
  }

  post-processor "manifest" {
    output     = "${path.root}/${var.manifest_name}"
    strip_path = true
  }
}
