"""Opaque credential holder. Read from the process environment ONLY by the authorized real runner,
after the authorization gate has passed. Never printed, logged, persisted or put into an error."""
from __future__ import annotations

from typing import Dict, Mapping

from . import contract as C
from .errors import AcquisitionRefused


class Credentials:
    __slots__ = ("_key", "_secret")

    def __init__(self, key_id: str, secret: str):
        self._key, self._secret = key_id, secret

    @classmethod
    def from_environment(cls, environ: Mapping[str, str]) -> "Credentials":
        key, secret = (environ.get(v) for v in C.CREDENTIAL_ENV_VARS)
        if not key or not secret:
            raise AcquisitionRefused("credentials_missing", "set " + " and ".join(C.CREDENTIAL_ENV_VARS))
        return cls(key, secret)

    def headers(self) -> Dict[str, str]:
        return dict(zip(C.CREDENTIAL_HEADERS, (self._key, self._secret)))

    def __repr__(self) -> str:
        return "Credentials(<redacted>)"

    __str__ = __repr__
