from django.test import TestCase, override_settings


class LaunchGuardTests(TestCase):
    """Do startu publicznego serwis ma być niewidoczny dla wyszukiwarek."""

    @override_settings(SITE_PUBLIC=False)
    def test_robots_blocks_everything_before_launch(self):
        r = self.client.get("/robots.txt")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Disallow: /\n", r.content.decode())
        self.assertEqual(r["X-Robots-Tag"], "noindex, nofollow")

    @override_settings(SITE_PUBLIC=True)
    def test_public_site_is_indexable(self):
        r = self.client.get("/robots.txt")
        self.assertNotIn("Disallow: /\n", r.content.decode())
        self.assertNotIn("X-Robots-Tag", r)

    @override_settings(SITE_PUBLIC=False)
    def test_coming_soon(self):
        r = self.client.get("/")
        self.assertContains(r, "SprzedanoZa.pl")
        self.assertEqual(r["X-Robots-Tag"], "noindex, nofollow")

    def test_healthz(self):
        r = self.client.get("/healthz")
        self.assertEqual(r.content, b"ok\n")
        self.assertIn("no-cache", r["Cache-Control"])
