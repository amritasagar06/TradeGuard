"""Download one dataset from data.gov.sg.

The API works in two steps: "initiate-download" asks for the file to be
prepared, then "poll-download" returns a temporary link to it.
"""

import json
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

API = "https://api-open.data.gov.sg/v1/public/api/datasets"
MAX_BYTES = 10 * 1024 * 1024
TIMEOUT_SECONDS = 30


class DownloadError(RuntimeError):
    pass


def _read(url: str) -> bytes:
    if urlsplit(url).scheme != "https":
        raise DownloadError("refusing a link that is not https")
    request = Request(url, headers={"User-Agent": "tradeguard-portfolio"})
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            data = response.read(MAX_BYTES + 1)
    except OSError as error:  # Covers HTTP errors, including rate limiting.
        raise DownloadError(f"request failed: {error}") from error
    if len(data) > MAX_BYTES:
        raise DownloadError("response is larger than expected")
    return data


def _read_json(url: str) -> dict:
    try:
        return json.loads(_read(url))
    except ValueError as error:
        raise DownloadError("the server did not return JSON") from error


def download_csv(dataset_id: str, attempts: int = 5, wait: float = 3.0) -> bytes:
    _read_json(f"{API}/{dataset_id}/initiate-download")
    for attempt in range(attempts):
        answer = _read_json(f"{API}/{dataset_id}/poll-download")
        link = (answer.get("data") or {}).get("url")
        if link:
            return _read(link)
        if attempt < attempts - 1:
            time.sleep(wait)
    raise DownloadError("the file was not ready; try again in a minute")
