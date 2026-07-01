"""Minimal, self-contained copy of the shipped model's inference path.

This is the *server-side oracle*: it must reproduce, byte-for-byte, what the
participant serves from their repo. Only the inference code + the frozen artifacts
live here — none of the training stack. Paths are resolved relative to this package,
so nothing reaches outside it.
"""
from .predict import predict_frame

__all__ = ["predict_frame"]
