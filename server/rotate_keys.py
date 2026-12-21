import base64
import hashlib
import json
import os
import shutil
import time
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

KEYS_DIR = "/opt/pipeguard/keys"
ARCHIVE_DIR = os.path.join(KEYS_DIR, "archive")
PRIV_PATH = os.path.join(KEYS_DIR, "ed25519_private.pem")
JWKS_PATH = os.path.join(KEYS_DIR, "jwks.json")
MAX_KEYS = 3


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def main() -> None:
    os.makedirs(ARCHIVE_DIR, mode=0o700, exist_ok=True)

    # 1. Mevcut özel anahtarı arşivle
    ts = time.strftime("%Y%m%d_%H%M%S", time.gmtime())
    if os.path.exists(PRIV_PATH):
        archive_priv = os.path.join(ARCHIVE_DIR, f"ed25519_private_{ts}.pem")
        shutil.copy2(PRIV_PATH, archive_priv)
        os.chmod(archive_priv, 0o600)

    # 2. Yeni Ed25519 anahtar çifti üret
    new_priv = ed25519.Ed25519PrivateKey.generate()
    pub_raw = new_priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    new_kid = "pg-" + hashlib.sha256(pub_raw).hexdigest()[:12]
    new_jwk = {
        "kty": "OKP",
        "crv": "Ed25519",
        "use": "sig",
        "alg": "EdDSA",
        "kid": new_kid,
        "x": b64u(pub_raw),
    }

    # 3. Mevcut jwks.json anahtarlarını koru, yeni anahtarı keys[0] olarak ekle
    existing_keys = []
    if os.path.exists(JWKS_PATH):
        with open(JWKS_PATH, "r", encoding="utf-8") as f:
            old_jwks = json.load(f)
            existing_keys = [k for k in old_jwks.get("keys", []) if k.get("kid") != new_kid]

    merged_keys = ([new_jwk] + existing_keys)[:MAX_KEYS]

    # 4. Özel anahtarı ve JWKS'i atomik yaz
    priv_tmp = PRIV_PATH + ".tmp"
    with open(priv_tmp, "wb") as f:
        f.write(
            new_priv.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
    os.chmod(priv_tmp, 0o600)
    os.replace(priv_tmp, PRIV_PATH)

    jwks_tmp = JWKS_PATH + ".tmp"
    with open(jwks_tmp, "w", encoding="utf-8") as f:
        json.dump({"keys": merged_keys}, f, indent=2)
    os.chmod(jwks_tmp, 0o644)
    os.replace(jwks_tmp, JWKS_PATH)

    print(f"ROTATE_OK new_kid={new_kid} total_jwks_keys={len(merged_keys)}")


if __name__ == "__main__":
    main()
