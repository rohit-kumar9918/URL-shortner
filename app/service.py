"""Business logic layer: validation, code generation, expiry. No HTTP, no SQL."""
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from . import base62
from .errors import (
    AliasTaken, CodeNotFound, InvalidAlias, InvalidExpiry, InvalidUrl, LinkExpired,
)
from .repository import CodeAlreadyExists

MAX_URL_LENGTH = 2048
ALIAS_PATTERN = re.compile(r"^[A-Za-z0-9_-]{3,30}$")
RESERVED_ALIASES = {"api", "static", "health"}
CODE_OFFSET = 62 ** 5          # makes generated codes at least 6 characters long
MAX_GENERATION_ATTEMPTS = 5


class UrlService:
    def __init__(self, repo, now_fn=None):
        self.repo = repo
        # The clock is injected so tests can fake time (dependency injection).
        self.now = now_fn or (lambda: datetime.now(timezone.utc))

    # ---------- public operations ----------
    def shorten(self, original_url, alias=None, expires_in_days=None) -> dict:
        url = self._validate_url(original_url)
        created_at = self.now()
        expires_at = self._compute_expiry(expires_in_days, created_at)

        if alias:
            code = self._validate_alias(alias)
            try:
                self.repo.insert(url, code, created_at.isoformat(), expires_at)
            except CodeAlreadyExists:
                raise AliasTaken(f"Alias '{code}' is already taken")
        else:
            code = self._create_generated(url, created_at.isoformat(), expires_at)

        return self.repo.find_by_code(code)

    def resolve(self, code: str) -> str:
        """Return the original URL for a code, and count the click."""
        record = self._get_active_record(code)
        self.repo.increment_clicks(code)
        return record["original_url"]

    def stats(self, code: str) -> dict:
        record = self.repo.find_by_code(code)
        if record is None:
            raise CodeNotFound("Short code not found")
        return record

    # ---------- internals ----------
    def _create_generated(self, url, created_at, expires_at) -> str:
        """Insert first to get a unique id, then derive the code from that id."""
        for _ in range(MAX_GENERATION_ATTEMPTS):
            row_id = self.repo.insert(url, None, created_at, expires_at)
            code = base62.encode(CODE_OFFSET + row_id)
            try:
                self.repo.set_code(row_id, code)
                return code
            except CodeAlreadyExists:       # a custom alias happened to use this code
                self.repo.delete(row_id)    # discard the row and try the next id
        raise RuntimeError("Could not generate a unique code")

    def _get_active_record(self, code: str) -> dict:
        record = self.repo.find_by_code(code)
        if record is None:
            raise CodeNotFound("Short code not found")
        if record["expires_at"] and datetime.fromisoformat(record["expires_at"]) <= self.now():
            raise LinkExpired("This link has expired")
        return record

    @staticmethod
    def _validate_url(url) -> str:
        if not isinstance(url, str):
            raise InvalidUrl("'url' is required and must be a string")
        url = url.strip()
        if not url or len(url) > MAX_URL_LENGTH:
            raise InvalidUrl(f"URL must be 1-{MAX_URL_LENGTH} characters")
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise InvalidUrl("URL must start with http:// or https:// and include a host")
        return url

    @staticmethod
    def _validate_alias(alias) -> str:
        if not isinstance(alias, str) or not ALIAS_PATTERN.match(alias):
            raise InvalidAlias("Alias must be 3-30 characters: letters, digits, '-' or '_'")
        if alias.lower() in RESERVED_ALIASES:
            raise InvalidAlias("That alias is reserved")
        return alias

    @staticmethod
    def _compute_expiry(days, created_at):
        if days is None:
            return None
        if isinstance(days, bool) or not isinstance(days, (int, float)) or not 0 < days <= 3650:
            raise InvalidExpiry("expires_in_days must be a number between 0 and 3650")
        return (created_at + timedelta(days=days)).isoformat()
