import base64
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from jose import JWTError, jwt
from pwdlib import PasswordHash
from cryptography.fernet import Fernet
from app.core.config import settings

password_hash = PasswordHash.recommended()
ALGORITHM = "HS256"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain password against the hashed representation."""
    return password_hash.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hashes a password with bcrypt salt."""
    return password_hash.hash(password)


def create_access_token(subject: str, expires_delta: Optional[timedelta] = None) -> str:
    """Generates a signed JWT access token for user authentication."""
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode = {
        "exp": expire,
        "sub": str(subject),
        "iat": datetime.now(timezone.utc),
        "type": "access_token"
    }
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decodes and validates a JWT token, returning payload or None if invalid/expired."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


def get_fernet_cipher() -> Fernet:
    """Derives a safe 32-byte url-safe base64 key for symmetric token encryption."""
    derived_key = hashlib.sha256(settings.ENCRYPTION_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(derived_key))


def encrypt_secret(secret_value: str) -> str:
    """Encrypts sensitive plaintext tokens (such as GitHub OAuth tokens)."""
    if not secret_value:
        return ""
    cipher = get_fernet_cipher()
    return cipher.encrypt(secret_value.encode()).decode()


def decrypt_secret(encrypted_value: str) -> str:
    """Decrypts ciphertext tokens back to plaintext."""
    if not encrypted_value:
        return ""
    try:
        cipher = get_fernet_cipher()
        return cipher.decrypt(encrypted_value.encode()).decode()
    except Exception:
        return ""
