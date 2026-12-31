import re
import unittest
from unittest.mock import patch
import os
from test_site import app
from portfolio_content import PROJECTS, SERVICES


class HardeningTest(unittest.TestCase):
    @patch.dict(os.environ, {'RENDER': 'true'})
    def test_public_pages_have_security_policy(self):
        client = app.test_client()
        for path in ['/', '/lab', '/privacy', '/received',
                     *('/services/' + key for key in SERVICES),
                     *('/projects/' + key for key in PROJECTS)]:
            with self.subTest(path=path):
                r = client.get(path)
                self.assertEqual(r.status_code, 200)
                self.assertEqual(r.headers['Strict-Transport-Security'], 'max-age=15552000')
                self.assertEqual(r.headers['X-Content-Type-Options'], 'nosniff')
                self.assertEqual(r.headers['X-Frame-Options'], 'DENY')
                self.assertEqual(r.headers['Referrer-Policy'], 'strict-origin-when-cross-origin')
                self.assertIn('geolocation=()', r.headers['Permissions-Policy'])
                policy = r.headers['Content-Security-Policy']
                self.assertIn("frame-ancestors 'none'", policy)
                self.assertIn("object-src 'none'", policy)
                self.assertNotIn("script-src 'unsafe-inline'", policy)
                self.assertRegex(policy, r"script-src 'self' 'nonce-[A-Za-z0-9_-]+'")

    def test_newsletter_nonce_is_matching_and_fresh(self):
        client = app.test_client()
        nonces = []
        for action in ('confirm', 'unsubscribe'):
            r = client.get('/newsletter/' + action)
            n = re.search(r'<script nonce="([^"]+)">', r.get_data(as_text=True))[1]
            self.assertIn("'nonce-" + n + "'", r.headers['Content-Security-Policy'])
            self.assertEqual(r.headers['Referrer-Policy'], 'no-referrer')
            self.assertEqual(r.headers['Cache-Control'], 'no-store')
            self.assertIn('noindex', r.headers['X-Robots-Tag'])
            nonces.append(n)
        self.assertNotEqual(*nonces)

    def test_health_and_static_assets(self):
        client = app.test_client()
        r = client.get('/healthz')
        self.assertEqual(r.json, {'status': 'ok'})
        self.assertEqual(r.headers['Cache-Control'], 'no-store')
        r = client.get('/static/hero.webp')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, 'image/webp')
        self.assertLess(len(r.data), 250000)
        self.assertIn('max-age=86400', r.headers['Cache-Control'])
        r.close()
        self.assertIn('/static/hero.webp', client.get('/').get_data(as_text=True))
        css = client.get('/static/style.css')
        self.assertIn('/static/hero.webp', css.get_data(as_text=True))
        css.close()
        self.assertEqual(client.post('/api/contact', json={}).headers['Cache-Control'], 'no-store')
        self.assertEqual(client.get('/admin/messages').headers['Cache-Control'], 'no-store')

    def test_cross_site_browser_posts_are_rejected(self):
        client = app.test_client()
        for path in ('/api/contact', '/api/lab-request', '/newsletter/confirm', '/admin/logout'):
            with self.subTest(path=path):
                self.assertEqual(client.post(path, headers={'Sec-Fetch-Site': 'cross-site'}).status_code, 403)
