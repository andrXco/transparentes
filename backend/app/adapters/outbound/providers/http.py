import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from app.application.ports import ProviderError

USER_AGENT = "transparentes-backend"
MAX_RESPONSE_BYTES = 1_000_000


@dataclass(frozen=True)
class HttpRequest:
    method: str
    url: str
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes | None = None

    def __repr__(self) -> str:  # never print credentials carried in headers
        return f"HttpRequest(method={self.method!r}, url={self.url!r})"


@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: bytes


Transport = Callable[[HttpRequest], HttpResponse]


def urllib_transport(timeout: float = 10.0) -> Transport:
    """Send HTTPS requests with the standard library, without retries."""

    def send(request: HttpRequest) -> HttpResponse:
        if not request.url.startswith("https://"):
            raise ProviderError("Providers are only reached over HTTPS")
        outgoing = urllib.request.Request(
            request.url, data=request.body, headers=dict(request.headers), method=request.method
        )
        try:
            with urllib.request.urlopen(outgoing, timeout=timeout) as response:  # noqa: S310 (HTTPS checked)
                return HttpResponse(response.status, response.read(MAX_RESPONSE_BYTES))
        except urllib.error.HTTPError as error:
            return HttpResponse(error.code, b"")
        except (urllib.error.URLError, TimeoutError):
            raise ProviderError("Provider unreachable") from None

    return send
