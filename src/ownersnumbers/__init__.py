# SPDX-License-Identifier: MIT
"""OwnersNumbers: does every figure in a text come from a source you can name?"""
from .check import NOT_CHECKED, PASS, SOURCED, UNSOURCED, Finding, Report, check
from .figures import Figure, Reader
from .writings import readable, typed_forms

__version__ = "0.2.0"
__all__ = ["check", "Report", "Finding", "Figure", "Reader", "readable", "typed_forms", "PASS", "SOURCED", "UNSOURCED", "NOT_CHECKED"]
