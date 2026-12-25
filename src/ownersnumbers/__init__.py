# SPDX-License-Identifier: MIT
"""OwnersNumbers: does every figure in a text come from a source you can name?"""
from .check import NOT_CHECKED, PASS, SOURCED, UNSOURCED, Finding, Report, check
from .figures import LIST_MARKERS, Figure, Reader

__version__ = "0.1.0"
__all__ = ["check", "Report", "Finding", "Figure", "Reader", "LIST_MARKERS", "PASS", "SOURCED", "UNSOURCED", "NOT_CHECKED"]
