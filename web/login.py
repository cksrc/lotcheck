"""banzai24 login for the owner: phone, WhatsApp code, saved token.

banzai24 wants a fresh captcha for every code it sends, so the code is requested from its own page in a
visible window. The owner answers whatever that page asks. The code and the token are handled here.
"""
import base64, json, os, re, threading, time, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN_FILE = os.path.join(ROOT, "banzai_token.json")  # same file and shape that bot.py reads
SITE = "https://banzai24.com"
API = SITE + "/api/pas-service/"
WINDOW_SECONDS = 240
PROFILE = os.path.join(ROOT, "browser-profile")

_lock = threading.Lock()
_flow = {"step": "phone", "phone": "", "error": "", "detail": "", "challenge": None, "run": 0}


class LoginError(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


def clean_phone(text):
    raw = str(text or "").strip()
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("00"):
        digits = digits[2:]
    elif not raw.startswith("+") and len(digits) == 8:
        digits = "357" + digits
    elif not raw.startswith("+"):
        return ""
    return "+" + digits if 8 <= len(digits) <= 15 else ""


def mask_phone(phone):
    return "%s •••• %s" % (phone[:4], phone[-3:]) if phone else ""


def _claims(token):
    try:
        part = token.split(".")[1]
        out = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        return out if isinstance(out, dict) else {}
    except (AttributeError, IndexError, ValueError):
        return {}


def saved_token():
    """The saved token while it is still valid, otherwise None."""
    try:
        with open(TOKEN_FILE, encoding="utf-8") as f:
            saved = json.load(f)
        if saved.get("token") and time.time() < float(saved["expires_at"]):
            return saved
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def _save_token(body):
    payload = json.loads(body)
    inner = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    token = inner.get("access_token") or inner.get("token")
    if not token:
        raise LoginError("no_token")
    expires = _claims(token).get("exp")
    if expires is None and inner.get("expires_in"):
        expires = time.time() + float(inner["expires_in"])
    if expires is None:
        raise LoginError("no_token")
    temp = TOKEN_FILE + ".tmp"
    if os.path.exists(temp):
        os.remove(temp)
    with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        json.dump({"raw": body, "token": token, "expires_at": expires}, f)
    os.replace(temp, TOKEN_FILE)


def status():
    saved = saved_token()
    phone = ""
    if saved:
        phone = str(_claims(saved["token"]).get("phone") or "")
        phone = "+" + phone.lstrip("+") if phone else ""
    with _lock:
        return {
            "logged_in": bool(saved),
            "phone_masked": mask_phone(phone),
            "connected_until": saved["expires_at"] if saved else None,
            "step": _flow["step"],
            "error": _flow["error"],
            "detail": _flow["detail"],
        }


def start(phone):
    """Open banzai24's login window for this phone. The saved token stays until a new one arrives."""
    wanted = clean_phone(phone)
    with _lock:
        if _flow["step"] == "window":
            return
        _flow["run"] += 1
        run = _flow["run"]
        _flow.update(step="window" if wanted else "phone", phone=wanted, error="" if wanted else "bad_phone",
                     detail="", challenge=None)
    if wanted:
        threading.Thread(target=_request_code, args=(run, wanted), daemon=True).start()


def cancel():
    with _lock:
        _flow["run"] += 1
        _flow.update(step="phone", error="", detail="", challenge=None)


def _finish(run, **values):
    with _lock:
        if _flow["run"] == run:
            _flow.update(values)


def _error_text(payload):
    err = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(err, dict):
        err = err.get("message") or err.get("code")
    return str(err)[:200] if err else ""


def _challenge(payload):
    data = payload.get("data") if isinstance(payload, dict) and isinstance(payload.get("data"), dict) else payload
    # The first reply includes a key and provider "null". That only opens the choice of how to send the code.
    provider = data.get("provider") if isinstance(data, dict) else None
    if isinstance(data, dict) and data.get("key") and provider and provider != "null":
        return {"key": data["key"], "provider": provider}
    return None


def _request_code(run, phone):
    try:
        challenge = _browser_challenge(run, phone)
        _finish(run, step="code", challenge=challenge, error="", detail="")
    except LoginError as e:
        _finish(run, step="phone", error=e.code, detail=e.detail)
    except Exception as e:
        print("login window failed:", type(e).__name__, str(e).splitlines()[0] if str(e) else "", flush=True)
        _finish(run, step="phone", error="window_failed", detail="")


def _browser_challenge(run, phone):
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        raise LoginError("no_browser")
    os.makedirs(PROFILE, exist_ok=True)
    with sync_playwright() as pw:
        try:
            context = pw.chromium.launch_persistent_context(
                PROFILE,
                channel="chrome",
                headless=False,
                viewport={"width": 1100, "height": 760},
                ignore_default_args=["--enable-automation"],
                args=["--disable-blink-features=AutomationControlled", "--window-size=1100,860"],
            )
        except Error as e:
            raise LoginError("no_browser" if "Executable doesn't exist" in str(e) or "chrome" in str(e).lower() else "window_failed")
        try:
            page = context.pages[0] if context.pages else context.new_page()
            replies = []
            page.on("response", lambda r: replies.append(r) if r.url.startswith(API + "request-code") else None)
            detail = ""
            try:
                page.goto(SITE + "/en", wait_until="domcontentloaded", timeout=45000)
                _fill_phone(page, phone)
                deadline = time.time() + WINDOW_SECONDS
                while time.time() < deadline:
                    with _lock:
                        if _flow["run"] != run:
                            raise LoginError("cancelled")
                    page.wait_for_timeout(300)
                    while replies:
                        try:
                            payload = replies.pop(0).json()
                        except ValueError:
                            continue
                        found = _challenge(payload)
                        if found:
                            found["cookies"] = "; ".join(
                                "%s=%s" % (c["name"], c["value"]) for c in page.context.cookies(SITE))
                            found["agent"] = page.evaluate("navigator.userAgent")
                            return found
                        detail = _error_text(payload) or detail
            except Error:
                if page.is_closed():
                    raise LoginError("window_closed", detail)
                raise
            raise LoginError("timeout", detail)
        finally:
            context.close()


def _fill_phone(page, phone):
    """Type the phone for the owner. If banzai24 changes its form, the owner can still type it in the window."""
    from playwright.sync_api import TimeoutError as Late
    try:
        page.wait_for_load_state("load", timeout=20000)
        field = page.locator("input.base-input-phone__input")
        for _ in range(5):
            page.locator("button:visible", has_text="Log in").first.click(timeout=5000)
            try:
                field.wait_for(timeout=3000)
                break
            except Late:
                continue
        page.wait_for_timeout(600)
        # The full number makes the form pick the country, but its mask then cuts the digits. The rest goes in after.
        field.fill(phone, timeout=5000)
        page.wait_for_timeout(600)
        dial = re.sub(r"\D", "", page.locator(".iti__selected-country").inner_text(timeout=5000).split("+")[-1])
        if not dial or not phone.startswith("+" + dial):
            return
        field.fill(phone[1 + len(dial):], timeout=5000)
        page.wait_for_timeout(600)
        if "+" + dial + re.sub(r"\D", "", field.input_value()) == phone:
            page.locator("button.auth-input-phone__form-button").click(timeout=5000)
    except Late:
        pass


def _post(name, body, challenge):
    req = urllib.request.Request(API + name, data=json.dumps(body).encode(), method="POST", headers={
        "Accept": "application/json", "Content-Type": "application/json", "Origin": SITE, "Referer": SITE + "/en",
        "User-Agent": challenge["agent"], "Cookie": challenge["cookies"],
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            detail = _error_text(json.loads(e.read().decode("utf-8", "replace")))
        except ValueError:
            detail = ""
        raise LoginError("code_refused" if e.code < 500 else "unreachable", detail)
    except OSError:
        raise LoginError("unreachable")
    try:
        payload = json.loads(text)
    except ValueError:
        raise LoginError("unreachable")
    if _error_text(payload):
        raise LoginError("code_refused", _error_text(payload))
    return text


def verify(code):
    """Check the WhatsApp code, then save the token banzai24 returns."""
    digits = re.sub(r"\D", "", str(code or ""))
    with _lock:
        run, challenge = _flow["run"], _flow["challenge"]
        _flow.update(error="", detail="")
    if not challenge:
        return _finish(run, step="phone", error="no_request")
    if not 4 <= len(digits) <= 6:
        return _finish(run, error="bad_code")
    who = {"key": challenge["key"], "provider": challenge["provider"]}
    try:
        _post("check-code", dict(who, code=digits), challenge)
        _save_token(_post("login", who, challenge))
    except LoginError as e:
        return _finish(run, error=e.code, detail=e.detail)
    _finish(run, step="phone", challenge=None)


def logout():
    cancel()
    try:
        os.remove(TOKEN_FILE)
    except FileNotFoundError:
        pass
