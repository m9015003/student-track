"""Password hashing and session tokens.

Passwords use PBKDF2-SHA256. Inside Cloudflare Workers the hashing runs on the
runtime's WebCrypto (fast, native); in local Python it uses hashlib. Both
produce identical hashes, so either side can verify the other's.
"""

import base64
import hashlib
import hmac
import secrets

ITERATIONS = 20_000  # Kept modest: Workers bill CPU time per request.
SESSION_DAYS = 14


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


async def _pbkdf2(password: str, salt: bytes, iterations: int) -> bytes:
    try:
        import js  # type: ignore
        from pyodide.ffi import to_js  # type: ignore
    except ImportError:
        return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)

    subtle = js.crypto.subtle
    key = await subtle.importKey(
        "raw", to_js(password.encode()), "PBKDF2", False, to_js(["deriveBits"])
    )
    params = to_js(
        {"name": "PBKDF2", "hash": "SHA-256", "salt": to_js(salt), "iterations": iterations},
        dict_converter=js.Object.fromEntries,
    )
    bits = await subtle.deriveBits(params, key, 256)
    return bytes(js.Uint8Array.new(bits).to_py())


async def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = await _pbkdf2(password, salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${_b64(salt)}${_b64(digest)}"


async def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt_b64, hash_b64 = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        digest = await _pbkdf2(password, base64.b64decode(salt_b64), int(iterations))
        return hmac.compare_digest(_b64(digest), hash_b64)
    except (ValueError, TypeError):
        return False


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())
