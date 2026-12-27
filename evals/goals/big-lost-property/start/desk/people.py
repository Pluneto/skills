import hashlib
import hmac
import secrets
from http.cookies import CookieError, SimpleCookie

COOKIE = "desk"


def digest(user, pin):
    return hashlib.sha256(f"{user}:{pin}".encode()).hexdigest()


class Sessions:
    def __init__(self, store):
        self.store, self.open = store, {}

    def sign_in(self, user, pin):
        known = self.store.users().get(user)
        if not known or not hmac.compare_digest(known["pin"], digest(user, pin)):
            return None
        key = secrets.token_urlsafe(24)
        self.open[key] = {"user": user, "token": secrets.token_urlsafe(24)}
        return key

    def sign_out(self, key):
        self.open.pop(key, None)

    def find(self, environ):
        try:
            cookie = SimpleCookie(environ.get("HTTP_COOKIE", "")).get(COOKIE)
        except CookieError:
            cookie = None
        session = self.open.get(cookie.value) if cookie else None
        known = self.store.users().get(session["user"]) if session else None
        return {**session, "key": cookie.value, "role": known["role"]} if known else None


def is_manager(person):
    return bool(person) and person["role"] == "manager"
