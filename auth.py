"""Giriş ve şifre işlemleri.

AppSheet'teki Users tablosunda şifreler düz metin tutuluyordu. Burada
PBKDF2 ile özetlenerek saklanır; içe aktarılan düz metin şifreler ilk
başarılı girişte otomatik olarak özetlenir.
"""
import hashlib
import hmac
import os

import db

PREFIX = "pbkdf2$"


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000)
    return f"{PREFIX}{salt.hex()}${dk.hex()}"


def check_password(pw: str, stored: str) -> bool:
    if not stored:
        return False
    if not stored.startswith(PREFIX):
        return hmac.compare_digest(pw, stored)
    salt_hex, dk_hex = stored[len(PREFIX):].split("$")
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt_hex), 200_000)
    return hmac.compare_digest(dk.hex(), dk_hex)


def login(username: str, password: str):
    username = (username or "").strip().lower()
    frame = db.df("Users", "WHERE lower(Username)=?", (username,))
    if frame.empty:
        return None
    user = frame.iloc[0].to_dict()
    if str(user.get("Active", "TRUE")).upper() in ("FALSE", "0", "HAYIR"):
        return None
    if not check_password(password, user.get("Password") or ""):
        return None
    if not str(user["Password"]).startswith(PREFIX):
        db.update("Users", user["Username"], {"Password": hash_password(password)})
    user.pop("Password", None)
    return user
