"""Criação e verificação de hashes Argon2id; não implementa sessão ou bloqueio."""
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

_HASHER = PasswordHasher(type=Type.ID)
_LIMITE_BYTES = 1024


def gerar_hash_senha(senha: str) -> str:
    if not isinstance(senha, str) or not senha or len(senha.encode("utf-8")) > _LIMITE_BYTES:
        raise ValueError("Informe uma senha válida.")
    return _HASHER.hash(senha)


def verificar_senha(senha: str, hash_armazenado: str) -> bool:
    if (not isinstance(senha, str) or not senha or len(senha.encode("utf-8")) > _LIMITE_BYTES
            or not isinstance(hash_armazenado, str) or not hash_armazenado.startswith("$argon2id$")):
        return False
    try:
        return _HASHER.verify(hash_armazenado, senha)
    except (VerificationError, InvalidHashError, UnicodeEncodeError):
        return False
