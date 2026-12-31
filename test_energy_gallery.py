import unittest
from test_site import app

class EnergyGalleryTest(unittest.TestCase):
    def setUp(self): self.client=app.test_client()

    def test_public_energy_gallery(self):
        page=self.client.get('/services/energy-power-systems')
        self.assertEqual(page.status_code,200)
        html=page.get_data(as_text=True)
        for marker in ('id="energy-systems"', 'Hybrid solar &amp; wind generation',
                       'Commercial rooftop solar PV', 'Residential inverter &amp; battery system',
                       'Solar-powered irrigation · Nigeria', 'Industrial control &amp; switchgear',
                       'Sani Maikatanga / SMMIMAGES', 'CC BY-SA 4.0', 'Photo credits'):
            self.assertIn(marker,html)
        for name in ('commercial-solar','residential-inverter','nigeria-solar-irrigation','power-controls','hybrid-solar-wind'):
            with self.client.get('/static/energy/'+name+'.webp') as asset:
                self.assertEqual(asset.status_code,200)
                self.assertEqual(asset.mimetype,'image/webp')
        for path in ('/','/lab'):
            self.assertIn('/services/energy-power-systems#energy-systems',self.client.get(path).get_data(as_text=True))
        for path in ('/services/software-development','/services/ai-integration','/services/e-architecture'):
            self.assertNotIn('id="energy-systems"',self.client.get(path).get_data(as_text=True))

if __name__=='__main__': unittest.main()
