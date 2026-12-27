import hashlib
import hmac
import http.client
import json
import re
from urllib.parse import urlsplit

TIMEOUT = 5


def message(form, submission):
    private = {field["name"] for field in form["fields"] if field.get("private")}
    values = {name: value for name, value in submission["values"].items() if name not in private}
    return json.dumps({"event": "submission.created", "form_id": form["id"], "submission_id": submission["id"],
                       "values": values}).encode()


def signature(secret, body):
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def retry_after(answer):
    text = answer.getheader("Retry-After", "").strip()
    return int(text) if answer.status in (429, 503) and re.fullmatch(r"[0-9]{1,9}", text) else 0


def send(hook, body, delivery_id):
    url = urlsplit(hook["url"])
    kind = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
    connection = kind(url.hostname, url.port, timeout=TIMEOUT)
    try:
        path = (url.path or "/") + (f"?{url.query}" if url.query else "")
        connection.request("POST", path, body, {"Content-Type": "application/json",
                                                "X-Signature": signature(hook["secret"], body),
                                                "X-Delivery-Id": str(delivery_id)})
        answer = connection.getresponse()
        return answer.status, retry_after(answer)
    except (OSError, ValueError, http.client.HTTPException):
        return 0, 0
    finally:
        connection.close()
