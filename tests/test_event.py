# mypy: disallow-untyped-defs=False
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules import event


class View:
    def __init__(self):
        self.refreshes = 0

    def refresh(self, _data):
        self.refreshes += 1


def test_reopening_a_collection_does_not_duplicate_refreshes():
    event.subscribers.clear()
    view = View()
    for _ in range(3):  # open the collection three times
        event.subscribe("Currency_Item_Changed", view.refresh)
    event.post_event("Currency_Item_Changed", "India")
    assert view.refreshes == 1


def test_unsubscribe_stops_refreshes():
    event.subscribers.clear()
    view = View()
    event.subscribe("Coin_Item_Changed", view.refresh)
    event.unsubscribe("Coin_Item_Changed", view.refresh)
    event.unsubscribe("Coin_Item_Changed", view.refresh)  # harmless twice
    event.post_event("Coin_Item_Changed", "India")
    assert view.refreshes == 0
    assert "Coin_Item_Changed" not in event.subscribers
