"""Agent accounts: register, sign in, reset a password.

Passwords and recovery codes are stored only as salted scrypt hashes. The app sends no email, so a forgotten password is
reset with a recovery code that is shown once, when the account is created. Five wrong tries lock the account for 15 minutes.
Errors carry a key of the UI texts, so both languages show the same message.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

from .database import Database, DuplicateError, utc_text, utc_time
from .schemas import clean_text

MAX_TRIES = 5
LOCK_MINUTES = 15
USERNAME = re.compile(r"[a-z0-9][a-z0-9_.-]{2,29}")
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"          # without I, L, O, 0 and 1, which are easy to misread


class AccountError(ValueError):
    """str(error) is a key of language.UI."""


def hash_secret(secret: str) -> str:
    salt = secrets.token_bytes(16)
    return f"scrypt$16384$8$1${salt.hex()}${hashlib.scrypt(secret.encode(), salt=salt, n=16384, r=8, p=1).hex()}"


def check_secret(secret: str, stored: str) -> bool:
    _, n, r, p, salt, digest = stored.split("$")
    return hmac.compare_digest(hashlib.scrypt(secret.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p)).hex(), digest)


UNKNOWN_USER = hash_secret(secrets.token_hex(16))         # checked when the user does not exist, so both cases take the same time


def new_recovery_code() -> str:
    return "-".join("".join(secrets.choice(CODE_ALPHABET) for _ in range(4)) for _ in range(4))


def _clean_code(code: str) -> str:
    return re.sub(r"[\s-]", "", code).upper()


def _check_password(password: str, repeat: str) -> None:
    if not 8 <= len(password) <= 128:
        raise AccountError("err_password")
    if password != repeat:
        raise AccountError("err_repeat")


class Accounts:
    def __init__(self, db: Database):
        self.db = db

    def register(self, username: str, full_name: str, email: str, password: str, repeat: str) -> str:
        """Create the account and return the recovery code. It cannot be shown again."""
        username, full_name, email = username.strip().lower(), " ".join(clean_text(full_name).split()), email.strip().lower()
        if not USERNAME.fullmatch(username):
            raise AccountError("err_username")
        if not 1 <= len(full_name) <= 80:
            raise AccountError("err_name")
        if len(email) > 254 or not EMAIL.fullmatch(email):
            raise AccountError("err_email")
        _check_password(password, repeat)
        code = new_recovery_code()
        try:
            self.db.run("INSERT INTO Users (username, full_name, email, password_hash, recovery_hash, created_at) VALUES (?,?,?,?,?,?)",
                        (username, full_name, email, hash_secret(password), hash_secret(_clean_code(code)), utc_text(self._now())))
        except DuplicateError:
            raise AccountError("err_taken") from None
        return code

    def sign_in(self, name: str, password: str) -> dict:
        user = self._verify(name, password, "password_hash", "err_sign_in")
        self.db.run("UPDATE Users SET last_login_at = ? WHERE username = ?", (utc_text(self._now()), user["username"]))
        return {"username": user["username"], "full_name": user["full_name"]}

    def reset_password(self, name: str, code: str, password: str, repeat: str) -> str:
        """Set a new password with the recovery code. The code works once; the new one is returned."""
        _check_password(password, repeat)
        user = self._verify(name, _clean_code(code), "recovery_hash", "err_reset")
        new_code = new_recovery_code()
        changed = self.db.run("UPDATE Users SET password_hash = ?, recovery_hash = ? WHERE username = ? AND recovery_hash = ?",
                              (hash_secret(password), hash_secret(_clean_code(new_code)), user["username"], user["recovery_hash"]))
        if not changed:                                 # the same code was used a moment ago in another window
            raise AccountError("err_reset")
        return new_code

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc).replace(microsecond=0)

    def _verify(self, name: str, secret: str, column: str, error: str) -> dict:
        name = name.strip().lower()
        rows = self.db.query("SELECT * FROM Users WHERE username = ? OR email = ?", (name, name))
        user = rows[0] if rows else None
        now = self._now()
        if user and user["locked_until"] and now < utc_time(user["locked_until"]):
            raise AccountError("err_locked")
        if len(secret) > 128 or not check_secret(secret, user[column] if user else UNKNOWN_USER):
            if user:
                # counted in the database, so parallel tries cannot skip the limit
                self.db.run("UPDATE Users SET failed_attempts = failed_attempts + 1 WHERE username = ?", (user["username"],))
                self.db.run("UPDATE Users SET failed_attempts = 0, locked_until = ? WHERE username = ? AND failed_attempts >= ?",
                            (utc_text(now + timedelta(minutes=LOCK_MINUTES)), user["username"], MAX_TRIES))
            raise AccountError(error)
        self.db.run("UPDATE Users SET failed_attempts = 0, locked_until = NULL WHERE username = ?", (user["username"],))
        return user
