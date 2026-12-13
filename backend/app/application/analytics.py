from typing import Protocol

Delivery = tuple[str, str, str, int]
Cell = tuple[str, str, str, int, int]


class AnalyticsGateway(Protocol):
    def aggregate(self, deliveries: list[Delivery]) -> list[Cell]: ...
