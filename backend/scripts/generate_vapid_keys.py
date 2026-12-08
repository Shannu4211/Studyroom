"""Make the two keys for daily reminders (web push). Run ONCE on your own computer:

    cd backend
    .venv\\Scripts\\activate        (Mac/Linux: source .venv/bin/activate)
    python scripts/generate_vapid_keys.py

Then copy the two lines into Render -> studyroom-api -> Environment.
Keep VAPID_PRIVATE_KEY secret (never commit it, never paste it in a chat).
If you make new keys later, everyone has to switch reminders on again.
"""
import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


key = ec.generate_private_key(ec.SECP256R1())
private_raw = key.private_numbers().private_value.to_bytes(32, "big")
public_raw = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)

print(f"VAPID_PUBLIC_KEY={b64url(public_raw)}")
print(f"VAPID_PRIVATE_KEY={b64url(private_raw)}")
