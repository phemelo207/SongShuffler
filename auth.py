"""Track login attempts for the assignment's single, predefined account."""

from collections.abc import Callable
from enum import Enum, auto
from hmac import compare_digest
from math import ceil
from time import monotonic

USERNAME = "user123"
PASSWORD = "Givemetheykey123"
MAX_FAILURES = 3
LOCKOUT_SECONDS = 5 * 60


class LoginResult(Enum):
    """Outcomes the console can act on without inspecting login state."""

    ACCEPTED = auto()
    REJECTED = auto()
    LOCKED = auto()


class Login:
    """Apply a five-minute lockout within the current app process."""

    def __init__(self, clock: Callable[[], float] = monotonic) -> None:
        """Use a monotonic clock so wall-clock changes cannot shorten the delay."""
        self._clock = clock
        self._failures = 0
        self._locked_until = 0.0

    def seconds_until_retry(self) -> int:
        """Report the remaining lockout, rounding up for the console."""
        return max(0, ceil(self._locked_until - self._clock()))

    def attempt(self, username: str, password: str) -> LoginResult:
        """Check credentials unless the process is currently locked."""
        now = self._clock()
        if now < self._locked_until:
            return LoginResult.LOCKED
        # Give the user a fresh set of attempts once the lockout expires.
        if self._locked_until:
            self._failures = 0
            self._locked_until = 0.0

        # Compare bytes so passwords with non-ASCII characters can be rejected normally.
        password_matches = compare_digest(password.encode("utf-8"), PASSWORD.encode("utf-8"))
        if username == USERNAME and password_matches:
            self._failures = 0
            return LoginResult.ACCEPTED

        self._failures += 1
        if self._failures == MAX_FAILURES:
            # Save the deadline instead of making the console sleep.
            self._locked_until = now + LOCKOUT_SECONDS
            return LoginResult.LOCKED
        return LoginResult.REJECTED
