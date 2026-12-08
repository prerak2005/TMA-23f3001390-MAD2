import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_email(email):
    return bool(email) and bool(EMAIL_RE.match(email))


def password_error(password, required=True):
    if not password:
        return "password is required" if required else None
    if len(password) < 6:
        return "password must be at least 6 characters"
    return None
