import os
import unittest
from unittest.mock import patch
from test_site import app


class PortfolioPagesTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch.dict(os.environ, RENDER='true', CONTACT_DELIVERY='google',
                CONTACT_RELAY_URL='https://script.google.com/macros/s/example/exec',
                CONTACT_RELAY_KEY='x'*48, CONTACT_NEWSLETTER_ENABLED='1')
    def test_home_retains_contact_and_adds_sections(self):
        home = self.client.get('/').get_data(as_text=True)
        for marker in ('id="projects"', 'id="about"', 'id="process"', 'id="contactForm"',
                       'name="newsletter" value="on"', 'action="/api/contact"',
                       'Smart building security systems', 'Evolving Architecture',
                       '/projects/secxion', '/projects/halt-shelter', '/projects/in-to-in',
                       '/services/software-development', '/services/e-architecture', '/services/ai-integration', 'CERTIFICATIONS AND LICENSING', '2623090261667'):
            self.assertIn(marker, home)
        self.assertNotIn('name="newsletter" value="on" checked', home)
        invalid = self.client.post('/api/contact', json={})
        self.assertEqual(invalid.status_code, 400)
        invalid_html = self.client.post('/api/contact', data={})
        self.assertEqual(invalid_html.status_code, 400)
        self.assertIn('id="projects"', invalid_html.get_data(as_text=True))
        self.assertIn('id="process"', invalid_html.get_data(as_text=True))

    def test_cases(self):
        for slug, status, asset in (
            ('secxion', 'Pre-launch', 'secxion-desktop.webp'),
            ('halt-shelter', 'Live', 'halt-desktop.webp'),
            ('in-to-in', 'Closed Alpha', 'intoin-public.webp')):
            page = self.client.get('/projects/' + slug)
            self.assertEqual(page.status_code, 200)
            self.assertIn(status, page.get_data(as_text=True))
            with self.client.get('/static/projects/' + asset) as image:
                self.assertEqual(image.status_code, 200)
                self.assertEqual(image.mimetype, 'image/webp')
        self.assertEqual(self.client.get('/projects/nonexistent').status_code, 404)

    def test_services(self):
        for slug in ('software-development', 'e-architecture', 'ai-integration', 'energy-power-systems'):
            page = self.client.get('/services/' + slug)
            self.assertEqual(page.status_code, 200)
            text = page.get_data(as_text=True)
            self.assertIn('href="/#consultation"', text)
            self.assertIn('href="/privacy"', text)
        self.assertEqual(self.client.get('/services/nonexistent').status_code, 404)


if __name__ == '__main__':
    unittest.main()
