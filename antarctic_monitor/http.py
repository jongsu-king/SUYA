"""재시도, 호스트별 동시성 제한, 공통 오류를 담은 HTTP 계층."""

from __future__ import annotations

import asyncio
import html
import logging
import re
from pathlib import Path
from urllib.parse import urlparse

import httpx

from . import __version__
from .i18n import msg

log = logging.getLogger(__name__)

USER_AGENT = f"suya/{__version__} (Antarctic ocean monitor; https://github.com/jongsu-king/SUYA)"
HOST_LIMITS = {
    "erddap.ifremer.fr": 2,
    "coastwatch.pfeg.noaa.gov": 2,
    "coastwatch.noaa.gov": 2,
    "tds.hycom.org": 2,
    "ncss.hycom.org": 2,
    "www.ncei.noaa.gov": 2,
    "osmc.noaa.gov": 2,
    "api.windy.com": 2,
}
DEFAULT_HOST_LIMIT = 4
INTERACTIVE_LIMIT = 2
CONNECT_TIMEOUT = 20.0
RETRYABLE_STATUS = {500, 502, 503, 504}
HTML_TAG = re.compile(r"</?(?:a|b|br|div|em|h[1-6]|hr|i|li|ol|p|span|strong|ul)(?:\s[^<>]*)?/?>", re.IGNORECASE)
HTML_ENTITY = re.compile(r"&#?\w+;")


class FetchError(Exception):
    """요청이 재시도 후에도 실패했습니다.

    ``data_time``은 실패하기 전에 저장한 자료의 최신 시각입니다. 저장한 것이 없으면 None입니다.
    """

    data_time: str | None = None


class Unreachable(FetchError):
    """모든 시도가 연결 단계에서 실패했습니다. DNS 실패처럼 요청이 서버에 닿지 못한 경우입니다."""


class RateLimited(FetchError):
    """호출 한도에 걸렸습니다. 재시도하지 않고 다음 주기로 넘깁니다.

    ``retry_after``는 한도가 풀릴 때까지 남은 초입니다. 모르면 None입니다.
    """

    retry_after: float | None = None


class NoData(FetchError):
    """서버가 '해당 조건에 데이터 없음'이라고 답했습니다. 실패가 아닙니다."""


def limits(timeout: float) -> httpx.Timeout:
    """응답은 timeout 초까지 기다리되 연결은 길어도 CONNECT_TIMEOUT 초만 기다립니다.

    요청에 숫자 하나만 주면 연결 제한까지 그 값이 되어, 닿지 않는 서버를 포기하는 데 몇 분이 걸립니다.
    """
    return httpx.Timeout(timeout, connect=min(timeout, CONNECT_TIMEOUT))


def failure_of(causes, text: str) -> FetchError:
    """여러 요청의 실패를 하나로 묶습니다. 하나도 서버에 닿지 못했을 때만 Unreachable 이 됩니다."""
    causes = list(causes)
    kind = Unreachable if causes and all(isinstance(cause, Unreachable) for cause in causes) else FetchError
    return kind(text)


class Fetcher:
    def __init__(self, client: httpx.AsyncClient | None = None, retries: int = 3, backoff: float = 2.0):
        self._client = client or httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT},
            follow_redirects=True,
            timeout=httpx.Timeout(60.0, connect=CONNECT_TIMEOUT),
        )
        self._retries = retries
        self._backoff = backoff
        self._semaphores: dict[tuple[str, bool], asyncio.Semaphore] = {}

    def _semaphore(self, url: str, interactive: bool = False) -> asyncio.Semaphore:
        """호스트별 동시 요청 제한. 대화형 요청은 별도의 작은 줄을 씁니다."""
        host = urlparse(url).netloc
        key = (host, interactive)
        if key not in self._semaphores:
            limit = INTERACTIVE_LIMIT if interactive else HOST_LIMITS.get(host, DEFAULT_HOST_LIMIT)
            self._semaphores[key] = asyncio.Semaphore(limit)
        return self._semaphores[key]

    async def aclose(self) -> None:
        await self._client.aclose()

    async def request(
        self,
        method: str,
        url: str,
        *,
        params: dict | None = None,
        json: dict | None = None,
        timeout: float = 60.0,
        interactive: bool = False,
    ) -> httpx.Response:
        """interactive=True는 사용자가 화면에서 기다리는 요청입니다. 같은 호스트로 가는 수집 작업 뒤에 줄 서지 않습니다."""
        last_error = "알 수 없는 오류"
        reached = False
        for attempt in range(self._retries):
            if attempt:
                await asyncio.sleep(self._backoff * 2 ** (attempt - 1))
            try:
                async with self._semaphore(url, interactive):
                    response = await self._client.request(method, url, params=params, json=json, timeout=limits(timeout))
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                reached = reached or not isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout))
                last_error = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
                continue
            if response.status_code == 429:
                raise RateLimited(short_body(response) or "HTTP 429")
            if response.status_code in RETRYABLE_STATUS:
                reached = True
                reason = short_body(response, 120)
                last_error = f"HTTP {response.status_code}: {reason}" if reason else f"HTTP {response.status_code}"
                continue
            return response
        failure = FetchError if reached else Unreachable
        raise failure(f"{urlparse(url).netloc}: {last_error}")

    async def get_text(
        self, url: str, *, params: dict | None = None, timeout: float = 60.0, interactive: bool = False
    ) -> str:
        response = await self.request("GET", url, params=params, timeout=timeout, interactive=interactive)
        if response.status_code >= 400:
            raise FetchError(f"HTTP {response.status_code}: {short_body(response)}")
        return response.text

    async def get_json(self, url: str, *, params: dict | None = None, timeout: float = 60.0, interactive: bool = False):
        response = await self.request("GET", url, params=params, timeout=timeout, interactive=interactive)
        if response.status_code >= 400:
            raise FetchError(f"HTTP {response.status_code}: {short_body(response)}")
        if response.status_code == 204:
            return None
        try:
            return response.json()
        except ValueError as exc:
            raise FetchError(msg("{host}: 답을 JSON으로 읽을 수 없습니다", host=urlparse(url).netloc)) from exc

    async def download(
        self, url: str, path, *, timeout: float = 900.0, progress=None, interactive: bool = True, resume: bool = False
    ):
        """큰 파일을 조각으로 받아 path에 씁니다. progress(받은 바이트, 전체 바이트)를 조각마다 부릅니다.

        resume=True이고 path에 받다 만 부분이 있으면 Range 요청으로 그 뒤부터 이어 받습니다. 서버가 범위를 받아 주지
        않으면 처음부터 다시 받습니다. 전송이 끊기면 받은 부분은 path에 남습니다.
        """
        path = Path(path)
        offset = path.stat().st_size if resume and path.exists() else 0
        try:
            while True:
                headers = {"Range": f"bytes={offset}-"} if offset else None
                async with self._semaphore(url, interactive):
                    async with self._client.stream("GET", url, timeout=limits(timeout), headers=headers) as response:
                        status = response.status_code
                        if offset and (status == 416 or (status == 206 and _range_start(response) != offset)):
                            offset = 0
                            continue
                        if status >= 400:
                            raise FetchError(f"HTTP {status}")
                        received = offset if status == 206 else 0
                        length = int(response.headers.get("content-length") or 0)
                        total = received + length if length else 0
                        with open(path, "ab" if received else "wb") as handle:
                            async for chunk in response.aiter_bytes(1 << 16):
                                handle.write(chunk)
                                received += len(chunk)
                                if progress:
                                    progress(received, total)
                        return path
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise FetchError(f"{urlparse(url).netloc}: {type(exc).__name__}") from exc


def _range_start(response: httpx.Response) -> int | None:
    """206 응답의 Content-Range가 알려 주는 첫 바이트 위치."""
    found = re.match(r"bytes (\d+)-", response.headers.get("content-range") or "")
    return int(found.group(1)) if found else None


def short_body(response: httpx.Response, limit: int = 200) -> str:
    """오류 응답 본문을 한 줄로 줄입니다. HTML 오류 페이지는 태그 대신 제목만 남기고, 제목 앞의 상태 코드는 뗍니다.

    글 속에 섞인 HTML 태그는 빈칸으로, ``&eacute;`` 같은 문자 참조는 그 글자로 바꾼 뒤에 길이를 자릅니다.
    """
    text = " ".join(response.text.split())
    if text[:1] == "<":
        title = re.search(r"<title[^>]*>(.*?)</title>", text, re.IGNORECASE | re.DOTALL)
        text = re.sub(rf"^{response.status_code}\s+", "", title.group(1).strip()) if title else ""
    text = HTML_ENTITY.sub(lambda found: html.unescape(found.group()), HTML_TAG.sub(" ", text))
    return " ".join(text.split())[:limit]
