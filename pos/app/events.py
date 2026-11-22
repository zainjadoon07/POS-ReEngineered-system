"""A tiny event bus (Observer pattern).

Legacy: managers called fireTableRowsInserted() on Swing table models to tell
screens that data changed, which tied the business code to Swing (CS-01).
Now a service just announces "this happened" and any number of listeners can
react. The service does not know or care who is listening.

Events used:
  "sale_completed"  -> payload: the Sale and its PriceBreakdown
  "stock_low"       -> payload: a Product that is now understocked (BR-16)
"""
import logging
from collections import defaultdict
from typing import Callable

log = logging.getLogger("pos.events")


class EventBus:
    def __init__(self):
        self._listeners = defaultdict(list)

    def subscribe(self, event_name: str, listener: Callable) -> None:
        self._listeners[event_name].append(listener)

    def publish(self, event_name: str, **payload) -> None:
        for listener in list(self._listeners[event_name]):
            listener(**payload)
