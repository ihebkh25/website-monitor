import asyncio
import contextlib
import ssl
from dataclasses import dataclass
from datetime import UTC, datetime

from app.checks.url_guard import Target

TIMEOUT = 5.0


@dataclass(frozen=True, slots=True)
class TLSResult:
    valid: bool
    days_left: int | None = None
    error: str | None = None


def days_left(not_after: str, now: datetime | None = None) -> int:
    expires = datetime.fromtimestamp(ssl.cert_time_to_seconds(not_after), UTC)
    return (expires - (now or datetime.now(UTC))).days


async def check_tls(target: Target) -> TLSResult:
    # always test 443, even if the user typed http://
    ctx = ssl.create_default_context()  # verifies chain + hostname
    try:
        async with asyncio.timeout(TIMEOUT):
            _, writer = await asyncio.open_connection(
                target.ip, 443, ssl=ctx, server_hostname=target.host
            )
    # cert error is a result, not a crash. has to come before OSError (subclass)
    except ssl.SSLCertVerificationError as e:
        return TLSResult(valid=False, error=e.verify_message)
    except (OSError, TimeoutError) as e:
        return TLSResult(valid=False, error=f"no https connection ({type(e).__name__})")

    try:
        cert = writer.get_extra_info("peercert")
    finally:
        writer.close()
        with contextlib.suppress(OSError):
            await writer.wait_closed()

    return TLSResult(valid=True, days_left=days_left(cert["notAfter"]))
