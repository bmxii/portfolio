import os
import unittest
from unittest.mock import patch
from test_site import app
from app import LAB_REQUEST_TYPES, LAB_AREAS

RELAY = dict(RENDER='true', CONTACT_DELIVERY='google',
             CONTACT_RELAY_URL='https://script.google.com/macros/s/example/exec',
             CONTACT_RELAY_KEY='x'*48, CONTACT_NEWSLETTER_ENABLED='1')

class LabRequestTest(unittest.TestCase):
    def setUp(self):
        self.client=app.test_client()
        self.data=dict(name='Synthetic QA', email='qa@example.org',
                       expertise='Electrical engineer', organization='Synthetic organization',
                       request_type=LAB_REQUEST_TYPES[3], research_area=LAB_AREAS[3],
                       portfolio='https://example.org/profile', message='Interested in research collaboration and test data.',
                       acknowledge='on', newsletter='on')

    @patch.dict(os.environ, RELAY)
    def test_lab_and_privacy_public_pages(self):
        lab=self.client.get('/lab').get_data(as_text=True)
        for marker in ('Secunit &amp; energy integration', 'Electrical Hashes &amp; NFT-linked records',
                       'id="collaborate"', 'action="/api/lab-request"', 'Lab membership request',
                       'Volunteer contribution', 'name="acknowledge"', 'name="expertise"', 'name="research_area"'):
            self.assertIn(marker,lab)
        self.assertNotIn('name="newsletter"',lab)
        self.assertIn('href="/lab#collaborate"',self.client.get('/').get_data(as_text=True))
        notice=self.client.get('/privacy').get_data(as_text=True)
        self.assertIn('Lab collaboration request forms',notice)
        self.assertIn('Lab admission',notice)

    @patch.dict(os.environ, RELAY)
    @patch('google_mail.submit',return_value=True)
    def test_valid_lab_request_routes_and_ignores_marketing(self, submit):
        for kind in LAB_REQUEST_TYPES:
            response=self.client.post('/api/lab-request',json=dict(self.data,request_type=kind))
            self.assertEqual(response.status_code,200)
            self.assertIn('Lab request',response.json['message'])
            values,reference=submit.call_args.args
            self.assertEqual(values['service'],'BMXII Lab: '+kind)
            self.assertIn('Research area: '+LAB_AREAS[3],values['message'])
            self.assertIn('Professional discipline: Electrical engineer',values['message'])
            self.assertIn('https://example.org/profile',values['message'])
            self.assertNotIn('newsletter',values)
        self.assertEqual(submit.call_count,len(LAB_REQUEST_TYPES))

    @patch.dict(os.environ, RELAY)
    @patch('google_mail.submit')
    def test_invalid_requests_never_reach_relay(self, submit):
        for changes in ({'request_type':'Invalid'}, {'research_area':'Invalid'}, {'expertise':''},
                        {'expertise':'one\r\ntwo'}, {'portfolio':'javascript:alert(1)'},
                        {'acknowledge':''}, {'message':'x'*3501}, {'website':'bot'}, {'email':'bad'}):
            with self.subTest(changes=changes):
                response=self.client.post('/api/lab-request',json=dict(self.data,**changes))
                self.assertEqual(response.status_code,400)
        submit.assert_not_called()

    @patch.dict(os.environ, RELAY)
    @patch('google_mail.submit',return_value=False)
    def test_unconfirmed_delivery_not_successful(self, submit):
        response=self.client.post('/api/lab-request',json=self.data)
        self.assertEqual(response.status_code,503)
        self.assertIn('couldn’t confirm delivery',response.json['error'])

    @patch.dict(os.environ, {**RELAY, 'CONTACT_RELAY_KEY':''})
    def test_relay_unavailable_shows_fallback(self):
        page=self.client.get('/lab').get_data(as_text=True)
        self.assertIn('Online submissions are temporarily unavailable',page)
        self.assertNotIn('id="labRequestForm"',page)
        self.assertEqual(self.client.post('/api/lab-request',json=self.data).status_code,503)

if __name__=='__main__':
    unittest.main()
