"""Download one banzai24 page. Any other host is refused before a request is made."""
import urllib.parse, urllib.request

HOST = "banzai24.com"


def allowed(url):
    parts = urllib.parse.urlsplit(url or "")
    return parts.scheme == "https" and parts.hostname == HOST


def download(url, token=None):
    if not allowed(url):
        raise ValueError("only https://banzai24.com/ is fetched")
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "text/html"}
    if token:
        headers["Cookie"] = "__uid=" + token
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def download_image(url, token=None):
    parts = urllib.parse.urlsplit(url or "")
    if not allowed(url) or not parts.path.startswith("/api/image-service/"):
        raise ValueError("only https://banzai24.com/ is fetched")
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "image/*"}
    if token:
        headers["Cookie"] = "__uid=" + token
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        final = r.geturl()
        if not allowed(final):
            raise ValueError("only https://banzai24.com/ is fetched")
        return r.read(), r.headers.get_content_type() or "image/jpeg"
