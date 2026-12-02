from app.clients.s2_client import S2Unavailable


class FakeS2Client:
    """Stands in for S2 in tests: no network."""

    def __init__(self, down: bool = False):
        self.down = down
        self.calls: list[tuple[str, str | None]] = []  # account created: (account_id, correlation_id)
        self.status_calls: list[tuple[str, bool, str | None]] = []  # status changed

    def account_created(self, account_id: str, correlation_id: str | None = None) -> None:
        self.calls.append((account_id, correlation_id))
        if self.down:
            raise S2Unavailable("fake S2 is down")

    def account_status_changed(self, account_id: str, active: bool, correlation_id: str | None = None) -> None:
        self.status_calls.append((account_id, active, correlation_id))
        if self.down:
            raise S2Unavailable("fake S2 is down")
