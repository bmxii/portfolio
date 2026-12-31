import os, unittest
from unittest.mock import patch
os.environ.update(DATABASE_URL='sqlite:///:memory:',PYTHON_DOTENV_DISABLED='1',SMTP_HOST='',ADMIN_PASSWORD='',FLASK_SECRET_KEY='')
from app import app
GOOGLE = dict(RENDER='true',CONTACT_STORE_READY='0',CONTACT_DELIVERY='google',
              CONTACT_RELAY_URL='https://script.google.com/macros/s/example/exec',
              CONTACT_RELAY_KEY='x'*48)
DATA=dict(name='Test visitor',email='test@example.org',message='Local only newsletter test')
class NewsletterFormTest(unittest.TestCase):
    @patch.dict(os.environ,GOOGLE)
    @patch('app.google_mail.submit',return_value=True)
    def test_checkbox_off_by_default(self, submit):
        client=app.test_client()
        os.environ.pop('CONTACT_NEWSLETTER_ENABLED',None)
        self.assertNotIn('name="newsletter"',client.get('/').get_data(as_text=True))
        self.assertTrue(client.post('/api/contact',json=dict(DATA,newsletter='on')).json['success'])
        self.assertNotIn('newsletter',submit.call_args.args[0])
    @patch.dict(os.environ,dict(GOOGLE,CONTACT_NEWSLETTER_ENABLED='1'))
    @patch('app.google_mail.submit',return_value=True)
    def test_unchecked_and_explicit_opt_in(self, submit):
        client=app.test_client()
        home=client.get('/').get_data(as_text=True)
        self.assertIn('name="newsletter" value="on"',home)
        self.assertNotIn('name="newsletter" value="on" checked',home)
        self.assertTrue(client.post('/api/contact',json=DATA).json['success'])
        self.assertNotIn('newsletter',submit.call_args.args[0])
        self.assertTrue(client.post('/api/contact',json=dict(DATA,newsletter='on')).json['success'])
        self.assertIs(submit.call_args.args[0]['newsletter'],True)
        self.assertTrue(client.post('/api/contact',json=dict(DATA,newsletter=True)).json['success'])
        self.assertNotIn('newsletter',submit.call_args.args[0])
    @patch.dict(os.environ,dict(GOOGLE,CONTACT_NEWSLETTER_ENABLED='1',CONTACT_RELAY_KEY=''))
    def test_fallback_disables_consent(self):
        client=app.test_client(); home=client.get('/').get_data(as_text=True)
        self.assertIn('Open email draft',home)
        self.assertNotIn('name="newsletter"',home)
        self.assertEqual(client.post('/api/contact',json=dict(DATA,newsletter='on')).status_code,503)
    @patch.dict(os.environ,dict(GOOGLE,CONTACT_NEWSLETTER_ENABLED='1'))
    @patch('app.google_mail.submit',return_value=False)
    def test_failed_relay_not_claimed_success(self, submit):
        response=app.test_client().post('/api/contact',json=dict(DATA,newsletter='on'))
        self.assertEqual(response.status_code,503)
        self.assertIn('confirm delivery',response.json['error'])
    @patch.dict(os.environ,GOOGLE)
    @patch('app.google_mail.newsletter_action')
    def test_own_domain_route_and_token_validation(self, relay):
        public=app.test_client()
        r=public.get('/newsletter/confirm')
        self.assertEqual(r.status_code,200)
        self.assertIn('location.hash',r.get_data(as_text=True))
        self.assertEqual(r.headers['Cache-Control'],'no-store')
        relay.assert_not_called()
        self.assertIn('Link unavailable',public.post('/newsletter/confirm',data={'token':'bad'}).get_data(as_text=True))
        relay.assert_not_called()
        relay.return_value={'status':'subscribed','unsubscribe_token':'b'*64}
        r=public.post('/newsletter/confirm',data={'token':'a'*64})
        relay.assert_called_once_with('confirm','a'*64)
        self.assertIn('You’re subscribed',r.get_data(as_text=True))
        self.assertIn('/newsletter/unsubscribe#'+'b'*64,r.get_data(as_text=True))
        relay.return_value={'status':'unsubscribed'}
        self.assertIn('Unsubscribed',public.post('/newsletter/unsubscribe',data={'token':'b'*64}).get_data(as_text=True))
if __name__=='__main__':
    unittest.main()
