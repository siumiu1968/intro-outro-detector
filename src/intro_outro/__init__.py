"""Offline, review-first discovery of opening and ending cues."""

from .detector import scan
from .media import Episode

__all__ = ["Episode", "scan"]
