###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The standalone information bubbles of a Map: ``add_bubble`` and ``remove_bubble``."""

from ._serialize import item_dict
from .objects import InfoBubble


class BubblesFeature:
    """The standalone information bubbles of a Map: ``add_bubble`` and ``remove_bubble``."""

    # What this feature needs from Map. Map declares each of them; tests/test_feature_contracts.py checks
    # that every `self.x` used below is listed here, and that Map really has it.
    _BUBBLE_TRAITS: tuple[str, ...]
    _bubbles: "list[InfoBubble]"
    _bubbles_data: list

    def add_bubble(self, bubble: InfoBubble) -> None:
        """Show ``bubble`` on the map. Adding a bubble that is already shown does nothing."""
        if not isinstance(bubble, InfoBubble):
            raise TypeError(f"add_bubble expects an InfoBubble instance, got {type(bubble).__name__}")
        if bubble in self._bubbles:
            return
        self._bubbles.append(bubble)
        bubble.observe(self._sync_bubbles, names=self._BUBBLE_TRAITS)
        self._sync_bubbles()

    def remove_bubble(self, bubble: InfoBubble) -> None:
        """Take ``bubble`` off the map. Removing a bubble that is not shown does nothing."""
        if bubble not in self._bubbles:
            return
        self._bubbles.remove(bubble)
        bubble.unobserve(self._sync_bubbles, names=self._BUBBLE_TRAITS)
        self._sync_bubbles()

    def bubbles(self) -> list[InfoBubble]:
        """The bubbles shown on the map, in the order they were added."""
        return list(self._bubbles)

    def _sync_bubbles(self, _change: dict | None = None) -> None:
        self._bubbles_data = [item_dict(b, self._BUBBLE_TRAITS) for b in self._bubbles]

    def _on_bubble_closed(self, content: dict) -> None:
        # The close button of a bubble was clicked: the bubble leaves the map in Python too.
        for bubble in list(self._bubbles):
            if id(bubble) == content.get("id"):
                self.remove_bubble(bubble)
