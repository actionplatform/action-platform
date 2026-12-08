"""OAuth and sign-in round trips come back to the instance's public URL: a caller-supplied origin is only accepted when it is that URL."""

from __future__ import annotations

from urllib.parse import parse_qs, unquote, urlparse

from tests.roles import ROLES, RoleCase
from tests.test_google_sign_in import GoogleCase

PUBLIC = "https://ap.example.com"
FOREIGN = "https://elsewhere.example"
PROVIDERS = ("github", "gitlab", "bitbucket", "sentry")
MANAGE = ("owner", "admin")
SAME_ORIGIN = (PUBLIC, f"{PUBLIC}/", "https://AP.example.com", f"{PUBLIC}:443")
OTHER_ORIGINS = (
    FOREIGN,
    "http://ap.example.com",
    "https://ap.example.com:8443",
    "https://ap.example.com.elsewhere.example",
    "not a url",
)


def redirect_uri(url: str) -> str:
    return parse_qs(urlparse(url).query)["redirect_uri"][0]


class OAuthOriginCase(RoleCase):
    def setUp(self):
        super().setUp()

        for provider in PROVIDERS:
            res = self.client.put(
                f"/api/v1/oauth/apps/{provider}",
                json={"client_id": "cid", "client_secret": "sec"},
                headers=self.h(),
            )
            assert res.status_code == 204, res.text

    def start(
        self,
        origin: str | None = PUBLIC,
        provider: str = "github",
        token: str | None = None,
        headers: dict | None = None,
    ):
        body = {"return_to": "/settings"}

        if origin is not None:
            body["origin"] = origin

        return self.client.post(
            f"/api/v1/oauth/{provider}/start",
            json=body,
            headers={**self.h(token), **(headers or {})},
        )


class StartOriginTest(OAuthOriginCase):
    def test_a_matching_origin_builds_the_callback_on_the_public_url(self):
        for provider in PROVIDERS:
            for origin in SAME_ORIGIN:
                with self.subTest(provider=provider, origin=origin):
                    res = self.start(origin, provider)

                    self.assertEqual(res.status_code, 200, res.text)
                    self.assertEqual(
                        redirect_uri(res.json()["url"]),
                        f"{PUBLIC}/api/oauth/{provider}/callback",
                    )

    def test_a_missing_origin_falls_back_to_the_public_url(self):
        for provider in PROVIDERS:
            with self.subTest(provider=provider):
                res = self.start(None, provider)

                self.assertEqual(res.status_code, 200, res.text)
                self.assertEqual(
                    redirect_uri(res.json()["url"]),
                    f"{PUBLIC}/api/oauth/{provider}/callback",
                )

    def test_another_scheme_host_or_port_is_refused(self):
        for provider in PROVIDERS:
            for origin in OTHER_ORIGINS:
                with self.subTest(provider=provider, origin=origin):
                    res = self.start(origin, provider)

                    self.assertEqual(res.status_code, 422, res.text)
                    self.assertIn(PUBLIC, res.json()["detail"])
                    self.assertNotIn("elsewhere", res.text)

    def test_each_role_gets_the_check_only_after_the_permission(self):
        for role in ROLES:
            self.as_role(role)
            ok = 200 if role in MANAGE else 403
            refused = 422 if role in MANAGE else 403

            with self.subTest(role=role):
                self.assertEqual(self.start(PUBLIC).status_code, ok)
                self.assertEqual(self.start(None).status_code, ok)
                self.assertEqual(self.start(FOREIGN).status_code, refused)
                self.assertEqual(
                    self.start("http://ap.example.com").status_code, refused
                )
                self.assertEqual(
                    self.start("https://ap.example.com:8443").status_code, refused
                )

    def test_a_limited_token_is_refused_whatever_the_origin(self):
        limited = self.token("read write")

        for origin in (PUBLIC, None, FOREIGN):
            with self.subTest(origin=origin):
                self.assertEqual(self.start(origin, token=limited).status_code, 403)

    def test_an_admin_token_still_has_its_origin_checked(self):
        admin = self.token("read write release admin")

        self.assertEqual(self.start(PUBLIC, token=admin).status_code, 200)
        self.assertEqual(self.start(FOREIGN, token=admin).status_code, 422)

    def test_a_user_of_another_organization_only_reaches_their_own(self):
        bob = self.outsider()
        configured = self.client.put(
            "/api/v1/oauth/apps/github",
            json={"client_id": "beta-cid", "client_secret": "sec"},
            headers=self.h(bob),
        )
        self.assertEqual(configured.status_code, 204, configured.text)
        target = {"X-Organization": self.org["id"]}

        started = self.start(PUBLIC, token=bob, headers=target)
        refused = self.start(FOREIGN, token=bob, headers=target)

        self.assertEqual(started.status_code, 200, started.text)
        self.assertEqual(
            parse_qs(urlparse(started.json()["url"]).query)["client_id"],
            ["beta-cid"],
        )
        self.assertEqual(refused.status_code, 422, refused.text)
        self.assertEqual(self.start(FOREIGN, token=bob).status_code, 422)

    def test_without_a_public_url_nothing_starts(self):
        self.app.state.public_url = ""

        for origin in (PUBLIC, None, FOREIGN):
            with self.subTest(origin=origin):
                res = self.start(origin)

                self.assertEqual(res.status_code, 422, res.text)
                self.assertIn("AP_PUBLIC_URL", res.json()["detail"])


class ReturnPathTest(OAuthOriginCase):
    def test_return_to_must_be_a_path_on_this_site(self):
        for path, status in (
            ("/connect/git", 200),
            (None, 200),
            ("https://elsewhere.example/x", 422),
            ("//elsewhere.example", 422),
            ("/\\elsewhere.example", 422),
            ("@elsewhere.example", 422),
        ):
            with self.subTest(path=path):
                started = self.client.post(
                    "/api/v1/oauth/github/start",
                    json={"origin": PUBLIC, "return_to": path},
                    headers=self.h(),
                )
                manifest = self.client.post(
                    "/api/v1/oauth/github/manifest",
                    json={"host": "ap.example.com", "return_to": path},
                    headers=self.h(),
                )

                self.assertEqual(started.status_code, status, started.text)
                self.assertEqual(manifest.status_code, status, manifest.text)


class CallbackOriginTest(OAuthOriginCase):
    def state(self) -> str:
        url = self.start(PUBLIC).json()["url"]

        return parse_qs(urlparse(url).query)["state"][0]

    def finish(self, origin: str | None, token: str | None = None):
        from app.services.integrations.hosts import github

        exchanged: list[str] = []
        self.patch(
            github.GithubProvider,
            "exchange_code",
            lambda _self, app, origin, code: (
                exchanged.append(origin) or ("access", None, None)
            ),
        )
        body = {"state": self.state(), "code": "c"}

        if origin is not None:
            body["origin"] = origin

        res = self.client.post(
            "/api/v1/oauth/github/callback", json=body, headers=self.h(token)
        )

        return res, exchanged

    def test_a_matching_or_missing_origin_exchanges_on_the_public_url(self):
        for origin in (PUBLIC, f"{PUBLIC}/", None):
            with self.subTest(origin=origin):
                res, exchanged = self.finish(origin)

                self.assertNotEqual(res.status_code, 422, res.text)
                self.assertEqual(exchanged, [PUBLIC])

    def test_a_foreign_origin_is_refused_before_the_exchange(self):
        for origin in OTHER_ORIGINS:
            with self.subTest(origin=origin):
                res, exchanged = self.finish(origin)

                self.assertEqual(res.status_code, 422, res.text)
                self.assertEqual(exchanged, [])


class ManifestOriginTest(OAuthOriginCase):
    def manifest(self, origin: str | None):
        body = {"host": "ap.example.com"}

        if origin is not None:
            body["origin"] = origin

        return self.client.post(
            "/api/v1/oauth/github/manifest", json=body, headers=self.h()
        )

    def test_the_manifest_points_only_at_the_public_url(self):
        for origin in (PUBLIC, None):
            with self.subTest(origin=origin):
                res = self.manifest(origin)

                self.assertEqual(res.status_code, 200, res.text)
                self.assertIn(PUBLIC, str(res.json()["manifest"]))

    def test_a_foreign_origin_gets_no_manifest(self):
        for origin in OTHER_ORIGINS:
            with self.subTest(origin=origin):
                self.assertEqual(self.manifest(origin).status_code, 422)

    def test_each_role(self):
        for role in ROLES:
            self.as_role(role)

            with self.subTest(role=role):
                self.assertEqual(
                    self.manifest(FOREIGN).status_code,
                    422 if role in MANAGE else 403,
                )


class GoogleOriginTest(GoogleCase):
    def begin(self, origin: str | None):
        body = {"next": "/projects"}

        if origin is not None:
            body["origin"] = origin

        return self.client.post("/api/auth/google/start", json=body)

    def test_the_redirect_uri_is_the_public_url(self):
        for origin in (PUBLIC, f"{PUBLIC}/", None):
            with self.subTest(origin=origin):
                res = self.begin(origin)

                self.assertEqual(res.status_code, 200, res.text)
                self.assertEqual(
                    unquote(redirect_uri(res.json()["url"])),
                    f"{PUBLIC}/api/sign-in/google/callback",
                )

    def test_a_foreign_origin_is_refused(self):
        for origin in OTHER_ORIGINS:
            with self.subTest(origin=origin):
                self.assertEqual(self.begin(origin).status_code, 422)

    def test_the_callback_refuses_a_foreign_origin(self):
        refused = self.google(origin=FOREIGN)

        self.assertEqual(refused.status_code, 422, refused.text)
        self.assertEqual(self.exchanged, [])

    def test_the_callback_exchanges_on_the_public_url(self):
        self.google(origin=None)

        self.assertEqual(
            self.exchanged[0][1]["redirect_uri"],
            f"{PUBLIC}/api/sign-in/google/callback",
        )
