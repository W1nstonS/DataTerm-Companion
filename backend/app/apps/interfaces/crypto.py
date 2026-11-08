import os
import uuid

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def load_public_key():
    with open("keys/public.pem", "rb") as f:
        return serialization.load_pem_public_key(f.read())


def load_private_key():
    with open("keys/private.pem", "rb") as f:
        return serialization.load_pem_private_key(f.read(), password=None)


def encrypt_file(data: bytes) -> tuple[bytes, bytes, bytes, str]:
    """
    Шифрует файл гибридной схемой.
    Возвращает: (ciphertext, encrypted_key, nonce, stored_name)
    """
    aes_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)

    aesgcm = AESGCM(aes_key)
    ciphertext = aesgcm.encrypt(nonce, data, None)

    public_key = load_public_key()
    encrypted_key = public_key.encrypt(
        aes_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )

    stored_name = f"{uuid.uuid4().hex}.enc"

    return ciphertext, encrypted_key, nonce, stored_name


def decrypt_file(
    ciphertext: bytes, encrypted_key: bytes, nonce: bytes
) -> bytes:
    """Расшифровывает файл приватным RSA-ключом."""
    private_key = load_private_key()
    aes_key = private_key.decrypt(
        encrypted_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )
    aesgcm = AESGCM(aes_key)
    return aesgcm.decrypt(nonce, ciphertext, None)