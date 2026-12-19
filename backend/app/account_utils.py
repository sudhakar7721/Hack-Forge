import re

from sqlalchemy import select


def normalize_username(value: str) -> str:
    username = value.strip().lower()
    if not 3 <= len(username) <= 100 or not re.fullmatch(r"[a-z0-9._@+-]+", username):
        raise ValueError("Username must be 3-100 characters using letters, numbers, '.', '_', '@', '+', or '-'.")
    return username


def default_password(display_name: str, role: str) -> str:
    name = re.sub(r"[^a-z0-9]+", "_", display_name.lower()).strip("_")
    role_name = re.sub(r"[^a-z0-9]+", "_", role.lower()).strip("_")
    if not name or not role_name:
        raise ValueError("A display name and role are required to create the default password.")
    password = f"{name}_{role_name}"
    if len(password.encode("utf-8")) > 72:
        raise ValueError("The name_role default password exceeds the 72-byte password limit.")
    return password


def available_username(db, preferred: str, user_model) -> str:
    base = normalize_username(preferred)
    candidate = base
    suffix = 2
    while db.scalar(select(user_model.id).where(user_model.username == candidate)):
        candidate = f"{base}_{suffix}"
        suffix += 1
    return candidate
