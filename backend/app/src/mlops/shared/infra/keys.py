"""Generate an SSH keypair per VM (Model B: the backend owns key creation).

We hand the participant a ready-to-use private key; the public half is injected
into Terraform's aws_key_pair. The private key is returned to the caller to store
and deliver — it is never written to disk here.
"""

from dataclasses import dataclass

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519


@dataclass
class KeyPair:
    private_openssh: str  # PEM the participant downloads (chmod 600, ssh -i)
    public_openssh: str   # "ssh-ed25519 AAAA..." for aws_key_pair


def generate_keypair() -> KeyPair:
    key = ed25519.Ed25519PrivateKey.generate()
    private = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.OpenSSH,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    public = key.public_key().public_bytes(
        encoding=serialization.Encoding.OpenSSH,
        format=serialization.PublicFormat.OpenSSH,
    ).decode()
    return KeyPair(private_openssh=private, public_openssh=public)
