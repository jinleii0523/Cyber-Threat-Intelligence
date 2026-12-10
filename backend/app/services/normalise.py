"""Canonicalisation of raw indicator strings into (type, value)."""

import ipaddress
import re
from urllib.parse import urlsplit, urlunsplit

from app.models.enums import IndicatorType

_RE_EMAIL = re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$")
_RE_CVE = re.compile(r"^CVE-\d{4}-\d{4,}$", re.IGNORECASE)
_RE_DOMAIN = re.compile(r"^(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))+$")
_RE_HASH = re.compile(r"^[a-fA-F0-9]{32}$|^[a-fA-F0-9]{40}$|^[a-fA-F0-9]{64}$")


def defang(value: str) -> str:
    """Turn common defanged forms back into real ones."""
    v = value.strip()
    v = re.sub(r"h(?:xx|tt)p", "http", v, flags=re.IGNORECASE)
    v = v.replace("[.]", ".").replace("(.)", ".").replace("[dot]", ".")
    v = v.replace("[:]", ":").replace("[at]", "@")
    return v


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def detect_type(value: str) -> IndicatorType | None:
    v = value.strip()
    if _is_ip(v):
        return IndicatorType.IP
    if _RE_CVE.match(v):
        return IndicatorType.CVE
    if _RE_HASH.match(v):
        return IndicatorType.HASH
    if _RE_EMAIL.match(v):
        return IndicatorType.EMAIL
    if v.lower().startswith(("http://", "https://", "ftp://")):
        return IndicatorType.URL
    if _RE_DOMAIN.match(v):
        return IndicatorType.DOMAIN
    return None


def _canonicalise(itype: IndicatorType, value: str) -> str:
    if itype in (IndicatorType.DOMAIN, IndicatorType.EMAIL):
        return value.lower()
    if itype == IndicatorType.CVE:
        return value.upper()
    if itype == IndicatorType.HASH:
        return value.lower()
    if itype == IndicatorType.URL:
        parts = urlsplit(value)
        host = parts.hostname.lower() if parts.hostname else ""
        netloc = host + (f":{parts.port}" if parts.port else "")
        return urlunsplit((parts.scheme.lower(), netloc, parts.path, parts.query, ""))
    if itype == IndicatorType.IP:
        return str(ipaddress.ip_address(value))
    return value


def normalise_indicator(value: str, declared_type: str | None = None) -> tuple[str, str] | None:
    """Return (type, canonical value) or None when the value is not a known IOC."""
    if not value:
        return None
    cleaned = defang(value)
    itype: IndicatorType | None
    if declared_type:
        try:
            itype = IndicatorType(declared_type)
        except ValueError:
            itype = None
    else:
        itype = None
    detected = detect_type(cleaned)
    if itype is None:
        itype = detected
    elif detected is not None and detected != itype:
        # Trust detection for obviously mismatched declared types (e.g. IP labelled domain).
        itype = detected
    if itype is None:
        return None
    return itype.value, _canonicalise(itype, cleaned)
