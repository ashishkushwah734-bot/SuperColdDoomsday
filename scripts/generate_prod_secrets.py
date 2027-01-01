import base64
import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def generate_secrets_dict() -> dict[str, str]:
    aes_key_b64 = base64.b64encode(os.urandom(32)).decode("ascii")
    private_key = Ed25519PrivateKey.generate()
    priv_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    pub_pem = (
        private_key.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("utf-8")
    )
    return {
        "AES_MASTER_KEY_B64": aes_key_b64,
        "JWT_ED25519_PRIVATE_KEY_PEM": priv_pem.strip().replace("\n", "\\n"),
        "JWT_ED25519_PUBLIC_KEY_PEM": pub_pem.strip().replace("\n", "\\n"),
    }


def main() -> None:
    target = Path(".env.production.local")
    secrets_map = generate_secrets_dict()
    lines = [
        "# Local gitignored production secrets template. Do NOT commit this file.",
        "APP_ENV=production",
        "DEBUG=false",
        "QUEUE_BACKEND=arq",
        "STORAGE_BACKEND=s3",
        "EXTRACTION_PROVIDER=gemini",
        "COOKIE_SAMESITE=none",
        "ARTIFACT_TTL_HOURS=24",
        "CORS_ALLOWED_ORIGINS=https://<your-vercel-domain>",
        "DATABASE_URL=<railway-postgres-url>",
        "REDIS_URL=<railway-or-upstash-redis-url>",
        "S3_ENDPOINT_URL=<bucket-https-endpoint>",
        "S3_BUCKET=<bucket-name>",
        "S3_ACCESS_KEY=<bucket-access-key>",
        "S3_SECRET_KEY=<bucket-secret-key>",
        "GEMINI_API_KEY=<paste-gemini-api-key>",
        f"AES_MASTER_KEY_B64={secrets_map['AES_MASTER_KEY_B64']}",
        f'JWT_ED25519_PRIVATE_KEY_PEM="{secrets_map["JWT_ED25519_PRIVATE_KEY_PEM"]}"',
        f'JWT_ED25519_PUBLIC_KEY_PEM="{secrets_map["JWT_ED25519_PUBLIC_KEY_PEM"]}"',
    ]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote generated Ed25519 + AES-256-GCM keys to {target} (gitignored).")


if __name__ == "__main__":
    main()
