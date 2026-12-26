"""HTTP calls shared by the clients of the external services."""

import requests

USER_AGENT = "pn-content/1.0 (https://github.com/HyacintheH/pn-odoo-addons)"


class ServiceError(Exception):
    """An external service refused the request or gave an unusable answer."""


class UncertainError(ServiceError):
    """The request was sent, but its result is unknown."""


def call(method, url, *, service, read_timeout, **kwargs):
    """JSON answer of a service. The errors never hold the headers (API keys)."""
    headers = {"User-Agent": USER_AGENT, **kwargs.pop("headers", {})}
    try:
        response = requests.request(
            method, url, headers=headers, timeout=(10, read_timeout), **kwargs
        )
    except requests.ConnectTimeout as exc:
        raise ServiceError(f"{service}: no connection") from exc
    except requests.RequestException as exc:
        raise UncertainError(f"{service}: {type(exc).__name__}") from exc
    try:
        data = response.json()
    except ValueError:
        data = None
    if not response.ok:
        raise ServiceError(f"{service}: HTTP {response.status_code} {_detail(data)}")
    if not isinstance(data, dict):
        raise UncertainError(f"{service}: unreadable answer")
    return data


def _detail(data):
    if not isinstance(data, dict):
        return ""
    error = data.get("error") or data.get("errors") or data.get("message") or ""
    if isinstance(error, list) and error:
        error = error[0]
    if isinstance(error, dict):
        error = error.get("message", "")
    return str(error)[:300]
