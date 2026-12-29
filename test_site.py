import os
import tempfile
import unittest
from unittest.mock import patch

tmp = tempfile.TemporaryDirectory()
os.environ.update(DATABASE_URL='sqlite:///' + tmp.name + '/test.db',
                  PYTHON_DOTENV_DISABLED='1', SMTP_HOST='', ADMIN_PASSWORD='', FLASK_SECRET_KEY='')
from app import app, db, Message, notify
import smtplib
from flask_migrate import upgrade


class WebsiteTest(unittest.TestCase):
    def test_contact(self):
        with app.app_context():
            upgrade(revision='3a86b4a0a10a')
            db.session.execute(db.text("INSERT INTO message(name,email,message) VALUES ('Sample','a@example.org','Existing inquiry')"))
            db.session.commit()
            upgrade()
            self.assertEqual(Message.query.one().message, 'Existing inquiry')
            client = app.test_client()
            self.assertEqual(client.get('/admin/messages').status_code, 404)
            home = client.get('/').get_data(as_text=True)
            self.assertIn('mailto:gabriel@bmxii.org', home)
            self.assertNotIn('tel:', home)
            self.assertIn('https://wa.me/', home)
            data = dict(name='Test visitor', email='test@example.org', organization='Example', message='Please discuss solar panels.')
            for bad in [[], dict(data, name=123), dict(data, email='test@'), dict(data, message='short'), dict(data, organization='x'*201)]:
                self.assertEqual(client.post('/api/contact', json=bad).status_code, 400)
            with patch.dict(os.environ, SMTP_HOST='smtp.example.org', SMTP_PORT='587', SMTP_USER='sender@example.org', SMTP_PASSWORD='dummy', CONTACT_FROM='sender@example.org'), patch('app.smtplib.SMTP') as smtp:
                self.assertTrue(client.post('/api/contact', json=data).json['success'])
                mail = smtp.return_value.send_message.call_args.args[0]
                connection = smtp.return_value
                connection.starttls.assert_called_once()
                connection.login.assert_called_once_with('sender@example.org', 'dummy')
                connection.send_message.assert_called_once()
                for value in data.values():
                    self.assertIn(value, mail.get_content())
                self.assertRegex(str(mail['Subject']), r'New BmXII project inquiry \[[0-9a-f]{10}\]')
                self.assertEqual(mail['To'], 'admin@bmxii.online')
                self.assertEqual(mail['Reply-To'], data['email'])
            with patch('app.notify', side_effect=TimeoutError):
                result = client.post('/api/contact', json=data).json
                self.assertEqual(result['notification'], 'unconfirmed')
                self.assertIn('saved', result['message'])
            self.assertEqual(Message.query.filter_by(organization='Example').count(), 2)
            db.drop_all()
            self.assertEqual(client.post('/api/contact', json=data).status_code, 503)

    @patch.dict(os.environ, SMTP_HOST='smtp.gmail.com', SMTP_PORT='465',
                SMTP_USER='sender@example.org', SMTP_PASSWORD='dummy', CONTACT_FROM='sender@example.org')
    @patch('app.smtplib.SMTP')
    @patch('app.smtplib.SMTP_SSL')
    def test_disconnect(self, secure, starttls):
        data = dict(email='visitor@example.org', message='Sample message')
        for connection in (secure.return_value, starttls.return_value):
            connection.esmtp_features = {'auth': 'PLAIN LOGIN'}
        secure.return_value.ehlo.side_effect = smtplib.SMTPServerDisconnected()
        notify(data)
        starttls.return_value.starttls.assert_called_once()
        starttls.return_value.send_message.assert_called_once()
        secure.return_value.send_message.assert_not_called()
        starttls.reset_mock()
        secure.return_value.ehlo.side_effect = None
        for failure in (smtplib.SMTPAuthenticationError(535, b'rejected'), smtplib.SMTPServerDisconnected()):
            secure.return_value.auth.side_effect = failure
            with self.assertRaises(type(failure)):
                notify(data)
            secure.return_value.send_message.assert_not_called()
            starttls.assert_not_called()
        secure.return_value.auth.side_effect = None
        secure.return_value.send_message.side_effect = smtplib.SMTPServerDisconnected()
        with self.assertRaises(smtplib.SMTPServerDisconnected):
            notify(data)
        starttls.assert_not_called()
        secure.return_value.send_message.side_effect = None
        secure.return_value.quit.side_effect = smtplib.SMTPServerDisconnected()
        notify(data)
        starttls.assert_not_called()

    @patch.dict(os.environ, RENDER='true', CONTACT_STORE_READY='0', CONTACT_DELIVERY='smtp')
    def test_offline_contact(self):
        client = app.test_client()
        self.assertIn('data-inbox="admin@bmxii.online"', client.get('/').get_data(as_text=True))
        self.assertEqual(client.post('/api/contact', json={}).status_code, 503)
        self.assertEqual(client.get('/admin/messages').status_code, 404)
        os.environ.update(CONTACT_STORE_READY='1', CONTACT_DELIVERY='')
        self.assertIn('Open email draft', client.get('/').get_data(as_text=True))
        os.environ['CONTACT_DELIVERY'] = 'smtp'
        self.assertIn('Send inquiry', client.get('/').get_data(as_text=True))

    @patch.dict(os.environ, RENDER='true', CONTACT_STORE_READY='0', CONTACT_DELIVERY='google',
                CONTACT_RELAY_URL='https://script.google.com/macros/s/example/exec',
                CONTACT_RELAY_KEY='x'*48)
    @patch('google_mail.requests.get')
    @patch('google_mail.requests.post')
    def test_google(self, post, get):
        client = app.test_client()
        data = dict(name='Local test', email='test@example.org', message='Example inquiry')
        post.return_value.status_code = 302
        post.return_value.headers = {'Location':'https://script.googleusercontent.com/macros/echo?id=1'}
        get.return_value.status_code = 200
        get.return_value.json.side_effect = lambda: {'accepted': post.call_args.kwargs['json']['reference']}
        self.assertTrue(client.post('/api/contact',json=data).json['success'])
        self.assertNotIn('json', get.call_args.kwargs)
        post.return_value.headers = {'Location':'https://example.org'}
        self.assertEqual(client.post('/api/contact',json=data).status_code,503)
        get.assert_called_once()
        os.environ['CONTACT_RELAY_KEY']=''
        self.assertIn('Open email draft',client.get('/').get_data(as_text=True))
