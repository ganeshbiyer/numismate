"""Tiny publish/subscribe bus used to refresh views after an item changes.

Handlers are registered at most once per event (bound methods compare equal
when they wrap the same function and object), and can be removed again, so
re-opening a collection never makes one save trigger several refreshes.
"""

from collections.abc import Callable

Handler = Callable[[object], None]

subscribers: dict[str, list[Handler]] = {}


def subscribe(event_type: str, fn: Handler) -> None:
    handlers = subscribers.setdefault(event_type, [])
    if fn not in handlers:
        handlers.append(fn)


def unsubscribe(event_type: str, fn: Handler) -> None:
    handlers = subscribers.get(event_type, [])
    if fn in handlers:
        handlers.remove(fn)
    if not handlers:
        subscribers.pop(event_type, None)


def post_event(event_type: str, data: object) -> None:
    # Iterate over a copy so a handler may (un)subscribe safely.
    for fn in list(subscribers.get(event_type, [])):
        fn(data)
