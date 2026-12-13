"""Failures specific to the service boundary."""

from scuti_bard import BardError


class QuotaExceeded(BardError):
    code = "quota_exceeded"


class IdentityRequired(BardError):
    code = "identity_required"
