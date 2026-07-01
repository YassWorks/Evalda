variable "region" {
  type    = string
  default = "eu-north-1"
}

variable "ami_id" {
  type        = string
  description = "scale-out AMI id (discovered from the Packer manifest)."
}

variable "instance_type" {
  # Deploy size. Biggest free-tier-eligible option (2 vCPU / 8 GB).
  type    = string
  default = "m7i-flex.large"
}

variable "vpc_id" {
  type = string
}

variable "subnet_id" {
  type        = string
  description = "Public subnet for the VM (needs egress for open-internet use)."
}

variable "team_id" {
  type        = string
  description = "Owning team; used for naming, tagging, and state isolation."
}

variable "public_key" {
  type        = string
  description = "Per-team SSH public key material injected at launch."
}

variable "participant_cidr" {
  type        = string
  description = "CIDR allowed to SSH in (the participant's address)."
}

variable "backend_cidr" {
  type        = string
  description = "CIDR (the backend's stable egress IP/32) allowed to reach the serving port. Cross-account, so this replaces the old same-VPC source-SG rule."
}

variable "serve_port" {
  type    = number
  default = 8080
}

variable "ttl_hours" {
  type        = number
  default     = 3
  description = "VM lifetime, tagged for the backend-scheduled teardown. Terraform does not enforce it."
}
