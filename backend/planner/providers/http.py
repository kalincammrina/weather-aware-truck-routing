from __future__ import annotations

import logging
import time
from typing import Any

import requests

from ..types import ProviderError

log = logging.getLogger(__name__)


class HttpClient:
    """Thin wrapper around requests with timeouts, one retry and clean errors."""

    def __init__(self, user_agent: str, timeout_s: float, retries: int = 1):
        self.session = requests.Session()
        self.session.headers["User-Agent"] = user_agent
        self.timeout_s = timeout_s
        self.retries = retries

    def get_json(self, url: str, params: dict[str, Any] | None, service: str) -> Any:
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout_s)
                if resp.status_code == 429 or resp.status_code >= 500:
                    raise requests.HTTPError(f"{resp.status_code} from {service}")
                if resp.status_code >= 400:
                    # 4xx from routing APIs usually still carries a JSON error body.
                    try:
                        return resp.json()
                    except ValueError:
                        raise ProviderError(f"{service} rejected the request.")
                return resp.json()
            except (requests.RequestException, ValueError) as exc:
                last_error = exc
                log.warning("%s request failed (attempt %s): %s", service, attempt + 1, exc)
                if attempt < self.retries:
                    time.sleep(0.6 * (attempt + 1))
        raise ProviderError(f"{service} is not responding right now. Please try again.") from last_error
