from __future__ import annotations

import io
import json
import unittest
import urllib.error
from datetime import datetime, timezone
from email.message import Message
from unittest import mock

from action_platform.core import rest


def headers(**values: str) -> Message:
    message = Message()

    for name, value in values.items():
        message[name.replace("_", "-")] = value

    return message


class Response:
    def __init__(self, body, status=200, **values):
        self.status = status
        self.headers = headers(**values)
        self._raw = json.dumps(body).encode()

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def failure(code, body=None, **values):
    return urllib.error.HTTPError(
        "https://api.example/x",
        code,
        "err",
        headers(**values),
        io.BytesIO(json.dumps(body or {}).encode()),
    )


class Cache:
    def __init__(self):
        self.rows = {}

    def load(self, url):
        return self.rows.get(url)

    def store(self, url, cached):
        self.rows[url] = cached


class Meter:
    def __init__(self):
        self.seen = []

    def observe(self, limit):
        self.seen.append(limit)


class ConditionalTest(unittest.TestCase):
    def test_stores_the_validator_then_serves_a_304_from_the_cache(self):
        cache = Cache()
        sent = []

        def answer(req, timeout):
            sent.append(dict(req.header_items()))

            if "If-none-match" in sent[-1]:
                raise failure(304)

            return Response([1], etag='"v1"')

        with (
            mock.patch.object(rest.destination, "urlopen", side_effect=answer),
            rest.transport(cache=cache),
        ):
            first = rest.call("GET", "https://api.example/x", {})
            second = rest.call("GET", "https://api.example/x", {})

        self.assertEqual((first, second), ([1], [1]))
        self.assertNotIn("If-none-match", sent[0])
        self.assertEqual(sent[1]["If-none-match"], '"v1"')

    def test_falls_back_to_last_modified(self):
        cache = Cache()
        cache.store(
            "https://api.example/x",
            rest.Cached(None, "Wed, 21 Oct 2026 07:28:00 GMT", [2]),
        )
        seen = {}

        def answer(req, timeout):
            seen.update(dict(req.header_items()))
            raise failure(304)

        with (
            mock.patch.object(rest.destination, "urlopen", side_effect=answer),
            rest.transport(cache=cache),
        ):
            body = rest.call("GET", "https://api.example/x", {})

        self.assertEqual(body, [2])
        self.assertEqual(seen["If-modified-since"], "Wed, 21 Oct 2026 07:28:00 GMT")

    def test_without_a_transport_nothing_is_sent_or_kept(self):
        with mock.patch.object(
            rest.destination, "urlopen", return_value=Response([3], etag='"v"')
        ) as opened:
            rest.call("GET", "https://api.example/x", {})

        self.assertNotIn("If-none-match", dict(opened.call_args[0][0].header_items()))


class QuotaTest(unittest.TestCase):
    def test_reads_github_and_gitlab_headers(self):
        github = rest.limit_of(
            headers(
                x_ratelimit_remaining="42",
                x_ratelimit_limit="5000",
                x_ratelimit_reset="1800000000",
            )
        )
        gitlab = rest.limit_of(
            headers(ratelimit_remaining="7", ratelimit_reset="1800000000")
        )

        self.assertEqual((github.remaining, github.limit), (42, 5000))
        self.assertEqual(
            github.reset_at,
            datetime.fromtimestamp(1800000000, timezone.utc).replace(tzinfo=None),
        )
        self.assertEqual(gitlab.remaining, 7)
        self.assertIsNone(rest.limit_of(headers()))

    def test_every_answer_reaches_the_meter(self):
        meter = Meter()

        with (
            mock.patch.object(
                rest.destination,
                "urlopen",
                return_value=Response(
                    [], x_ratelimit_remaining="10", x_ratelimit_reset="1800000000"
                ),
            ),
            rest.transport(meter=meter),
        ):
            rest.call("GET", "https://api.example/x", {})

        self.assertEqual(meter.seen[0].remaining, 10)

    def test_a_spent_quota_is_rate_limited_with_its_reset(self):
        error = failure(
            403,
            {"message": "API rate limit exceeded"},
            x_ratelimit_remaining="0",
            x_ratelimit_reset="1800000000",
        )

        with (
            mock.patch.object(rest.destination, "urlopen", side_effect=error),
            self.assertRaises(rest.RateLimited) as caught,
        ):
            rest.call("GET", "https://api.example/x", {})

        self.assertEqual(caught.exception.reset_at.year, 2027)

    def test_retry_after_alone_is_a_spent_quota(self):
        error = failure(429, {"message": "slow down"}, retry_after="30")

        with (
            mock.patch.object(rest.destination, "urlopen", side_effect=error),
            self.assertRaises(rest.RateLimited),
        ):
            rest.call("GET", "https://api.example/x", {})

    def test_a_plain_403_stays_a_provider_error(self):
        with (
            mock.patch.object(
                rest.destination,
                "urlopen",
                side_effect=failure(403, {"message": "forbidden"}),
            ),
            self.assertRaises(rest.ProviderError) as caught,
        ):
            rest.call("GET", "https://api.example/x", {})

        self.assertNotIsInstance(caught.exception, rest.RateLimited)
