"""Talk to the running app."""
import json
import threading
import uuid
from http.client import HTTPConnection
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from medsearch.common import URL


_thread = threading.local()


def get_bytes(path):
    """Reuses one connection per thread: thousands of new ones would use up the computer's ports."""
    if not hasattr(_thread, "connection"):
        _thread.connection = HTTPConnection(urlsplit(URL).netloc, timeout=120)
    _thread.connection.request("GET", path)
    response = _thread.connection.getresponse()
    body = response.read()
    assert response.status == 200, f"{path} answered {response.status}"
    return body


def get(path, **params):
    return json.loads(get_bytes(path + ("?" + urlencode(params) if params else "")))


def upload(jpeg):
    boundary = uuid.uuid4().hex
    body = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="scan.jpg"\r\n'
        "Content-Type: image/jpeg\r\n\r\n"
    ).encode() + jpeg + f"\r\n--{boundary}--\r\n".encode()
    headers = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
    return json.load(urlopen(Request(URL + "/api/search_image", body, headers), timeout=120))
