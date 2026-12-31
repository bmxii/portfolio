"""HTTPS-only relay to the business's Google Apps Script deployment."""
import os
import re
from urllib.parse import urlsplit
import requests


def enabled():
    return (os.getenv('CONTACT_DELIVERY') == 'google' and
            len(os.getenv('CONTACT_RELAY_KEY','')) >= 40 and
            bool(re.fullmatch(r'https://script\.google\.com/macros/s/[\w-]+/exec',
                              os.getenv('CONTACT_RELAY_URL',''))))


def _request(payload):
    if not enabled():
        return None
    response = requests.post(os.environ['CONTACT_RELAY_URL'], json={
        'key': os.environ['CONTACT_RELAY_KEY'], **payload
    }, timeout=(4, 12), allow_redirects=False)
    # ContentService returns a one-time read URL. Do not forward the secret.
    if response.status_code in (302, 303):
        location = response.headers.get('Location', '')
        url = urlsplit(location)
        if (url.scheme, url.netloc) != ('https', 'script.googleusercontent.com'):
            return None
        response = requests.get(location, timeout=(3, 5), allow_redirects=False)
    if response.status_code != 200:
        return None
    return response.json()


def submit(values, reference):
    return _request({'reference': reference, 'fields': values}) == {'accepted': reference}


def newsletter_action(action, token):
    if action not in ('confirm', 'unsubscribe') or not re.fullmatch(r'[0-9a-f]{64}', token):
        return {'status': 'invalid'}
    result = _request({'operation': 'newsletter', 'action': action, 'token': token})
    if not isinstance(result, dict) or result.get('status') not in ('subscribed', 'unsubscribed', 'invalid', 'retry'):
        return {'status': 'retry'}
    if result.get('status') == 'subscribed' and re.fullmatch(r'[0-9a-f]{64}', str(result.get('unsubscribe_token',''))):
        return {'status': 'subscribed', 'unsubscribe_token': result['unsubscribe_token']}
    return {'status': result['status']}
