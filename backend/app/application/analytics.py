from typing import Protocol

# The final field is the distinct merchant count for the whole fixed cell.
Delivery = tuple[str, str, str, int, int]
Cell = tuple[str, str, str, int, int, int]


class AnalyticsGateway(Protocol):
    def aggregate(self, deliveries: list[Delivery]) -> list[Cell]: ...
