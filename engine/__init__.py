"""Reusable, transport-independent OrcaSlicer engine for ProtoSlice v2.

The HTTP adapter lives separately in versions/v2.
"""
from .models import SliceRequest, SliceSettings, SliceResult, SliceMetrics, SlicingError
from .profiles import ProfileCatalog, ResolvedProfiles
from .slicer import SlicingEngine

__all__ = [
    "SliceRequest", "SliceSettings", "SliceResult", "SliceMetrics",
    "SlicingError", "ProfileCatalog", "ResolvedProfiles", "SlicingEngine",
]
