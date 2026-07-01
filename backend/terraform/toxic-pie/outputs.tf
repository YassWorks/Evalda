output "instance_id" {
  value = aws_instance.vm.id
}

output "public_ip" {
  value = aws_instance.vm.public_ip
}

output "private_ip" {
  value = aws_instance.vm.private_ip
}

# The grading loop closes on this: the worker reads it into mlops_submissions.endpoint_url.
# MUST be the PUBLIC IP: the VM lives in a different account from the backend, so there's no
# shared private network. The graded port is locked to backend_cidr, so only the backend's
# egress IP can actually reach it over the internet.
output "endpoint_url" {
  value = "http://${aws_instance.vm.public_ip}:${var.serve_port}"
}
