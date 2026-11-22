"""Errors that services raise and the web layer shows to the user.

Legacy problem (CS-07, BUG-04): errors were printed with printStackTrace()
or returned as true/false that nobody checked. Now every broken rule raises
one of these, and the web layer turns it into a message on the screen.
"""


class PosError(Exception):
    """Base class for all expected (user-facing) errors."""


class ValidationError(PosError):
    """The input is in the wrong shape (blank, not a number, too long...)."""


class NotFoundError(PosError):
    """Something the user asked for does not exist."""


class BusinessRuleError(PosError):
    """The input is fine, but a shop rule says no (not enough stock...)."""
