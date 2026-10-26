"""Genera un par VAPID URL-safe para copiarlo al gestor de secretos."""

from base64 import urlsafe_b64encode

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def encode(value: bytes) -> str:
    return urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


private_key = ec.generate_private_key(ec.SECP256R1())
private_value = private_key.private_numbers().private_value.to_bytes(32, "big")
public_value = private_key.public_key().public_bytes(
    Encoding.X962, PublicFormat.UncompressedPoint
)

print(f"VAPID_PUBLIC_KEY={encode(public_value)}")
print(f"VAPID_PRIVATE_KEY={encode(private_value)}")
