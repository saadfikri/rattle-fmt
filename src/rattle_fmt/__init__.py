"""rattle-fmt — Code formatter for the Rattle programming language."""

from rattle_fmt._formatter import VERSION, format_source, format_line, main

__version__ = VERSION
__all__ = ["format_source", "format_line", "main", "VERSION"]
