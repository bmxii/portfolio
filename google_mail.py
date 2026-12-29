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


def submit(values, reference):
    if not enabled():
        return False
    response = requests.post(os.environ['CONTACT_RELAY_URL'], json={
        'key': os.environ['CONTACT_RELAY_KEY'], 'reference': reference, 'fields': values
    }, timeout=(4, 12), allow_redirects=False)
    # ContentService returns a one-time read URL. Do not forward the secret.
    if response.status_code in (302, 303):
        location = response.headers.get('Location', '')
        url = urlsplit(location)
        if (url.scheme, url.netloc) != ('https', 'script.googleusercontent.com'):
            return False
        response = requests.get(location, timeout=(3, 5), allow_redirects=False)
    if response.status_code != 200:
        return False
    return response.json() == {'accepted': reference}
