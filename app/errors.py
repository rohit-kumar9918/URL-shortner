"""Custom errors. Each one carries the HTTP status code it should produce."""


class ShortenerError(Exception):
    status_code = 400


class InvalidUrl(ShortenerError):
    status_code = 400


class InvalidAlias(ShortenerError):
    status_code = 400


class InvalidExpiry(ShortenerError):
    status_code = 400


class AliasTaken(ShortenerError):
    status_code = 409


class CodeNotFound(ShortenerError):
    status_code = 404


class LinkExpired(ShortenerError):
    status_code = 410
