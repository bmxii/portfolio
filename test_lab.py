import unittest
from test_site import app
from unittest.mock import patch
import os

class LabTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @patch.dict(os.environ, RENDER='true', CONTACT_DELIVERY='google',
                CONTACT_RELAY_URL='https://script.google.com/macros/s/example/exec',
                CONTACT_RELAY_KEY='x'*48, CONTACT_NEWSLETTER_ENABLED='1')
    def test_lab_navigation_and_form(self):
        home=self.client.get('/').get_data(as_text=True)
        for marker in ('id="lab"', 'href="/lab"', 'href="/lab#ongoing"',
                       'name="newsletter" value="on"', 'id="contactForm"'):
            self.assertIn(marker, home)
        self.assertNotIn('name="newsletter" value="on" checked', home)
        invalid=self.client.post('/api/contact', data={})
        self.assertEqual(400, invalid.status_code)
        self.assertIn('href="/lab#ongoing"', invalid.get_data(as_text=True))

    def test_lab_content_and_assets(self):
        page=self.client.get('/lab')
        self.assertEqual(page.status_code,200)
        for marker in ('Ongoing Projects Live', 'id="ongoing"', 'id="research"', 'Applied AI &amp; neural networks', '/services/ai-integration',
                       'BMXII Lab · Workspace visualization', 'electrical research, analysis and hardware prototyping', 'Reference photograph · rooftop solar design study',
                       'Pre-launch', 'CLOSED ALPHA', 'href="/#consultation"',
                       'href="/projects/secxion"', 'href="/projects/in-to-in"', 'Integrated AI.', 'energy-demand forecasting'):
            self.assertIn(marker.lower(), page.get_data(as_text=True).lower())
        self.assertNotIn('href="/projects/halt-shelter"', page.get_data(as_text=True))
        for asset in ('workspace.webp','energy.webp','software.webp'):
            with self.client.get('/static/lab/'+asset) as img:
                self.assertEqual(img.status_code,200)
                self.assertEqual(img.mimetype,'image/webp')

if __name__=='__main__':
    unittest.main()
