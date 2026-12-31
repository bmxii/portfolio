import json
import re
import unittest
from html.parser import HTMLParser
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from test_site import app
from portfolio_content import PROJECTS, SERVICES

BASE = 'https://bmxii.org'
NS = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
MARKETING = ['/', '/lab', *('/services/' + k for k in SERVICES),
             *('/projects/' + k for k in PROJECTS)]


class HeadParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonical = []
        self.meta = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'link' and a.get('rel') == 'canonical':
            self.canonical.append(a.get('href'))
        if tag == 'meta':
            name = a.get('name') or a.get('property')
            if name:
                self.meta[name] = a.get('content')


class SEOTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_sitemap_from_catalog_and_crawler_discovery(self):
        r = self.client.get('/sitemap.xml', headers={'Host': 'example.test'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, 'application/xml')
        loc = [node.text for node in ET.fromstring(r.data).findall('s:url/s:loc', NS)]
        expected = [BASE + p for p in MARKETING + ['/privacy']]
        self.assertEqual(set(loc), set(expected))
        self.assertEqual(len(loc), len(set(loc)))
        self.assertEqual(len(loc), 2 + len(SERVICES) + len(PROJECTS) + 1)
        for uri in loc:
            page = self.client.get(urlsplit(uri).path)
            self.assertEqual(page.status_code, 200, uri)
            parser = HeadParser()
            parser.feed(page.get_data(as_text=True))
            self.assertEqual(parser.canonical, [uri])
            self.assertNotIn('noindex', page.headers.get('X-Robots-Tag', ''))
        robots = self.client.get('/robots.txt')
        self.assertEqual(robots.status_code, 200)
        self.assertEqual(robots.mimetype, 'text/plain')
        self.assertIn('User-agent: *', robots.get_data(as_text=True))
        self.assertIn('Sitemap: ' + BASE + '/sitemap.xml', robots.get_data(as_text=True))

    def test_marketing_metadata_unique_and_social_images_valid(self):
        titles, descriptions = set(), set()
        for path in MARKETING:
            with self.subTest(path=path):
                r = self.client.get(path + '?utm_source=qa',
                                    headers={'Host':'example.test'})
                self.assertEqual(r.status_code, 200)
                html = r.get_data(as_text=True)
                parser = HeadParser()
                parser.feed(html)
                title = parser.meta['og:title']
                description = parser.meta['description']
                self.assertIn('BmXII', title.replace('BMXII', 'BmXII'))
                self.assertNotIn(title, titles)
                self.assertNotIn(description, descriptions)
                titles.add(title)
                descriptions.add(description)
                self.assertEqual(parser.canonical, [BASE + path])
                self.assertEqual(parser.meta['og:url'], BASE + path)
                self.assertEqual(parser.meta['og:description'], description)
                self.assertEqual(parser.meta['twitter:title'], title)
                self.assertTrue(parser.meta['og:image'].startswith(BASE + '/static/'))
                img = self.client.get(urlsplit(parser.meta['og:image']).path)
                self.assertEqual(img.status_code, 200)
                self.assertTrue(img.mimetype.startswith('image/'))
                img.close()

    def test_organization_markup_uses_actual_brand_and_csp_nonce(self):
        r = self.client.get('/')
        html = r.get_data(as_text=True)
        match = re.search(r'<script type="application/ld\+json" nonce="([^"]+)">(.*?)</script>', html, re.S)
        self.assertIsNotNone(match)
        self.assertIn("'nonce-" + match[1] + "'", r.headers['Content-Security-Policy'])
        graph = json.loads(match[2])['@graph']
        org, website = graph
        self.assertEqual(org['@type'], 'Organization')
        self.assertEqual(org['legalName'], 'Boardman12 E-Architecture Bmxii Lab')
        self.assertEqual(org['url'], BASE + '/')
        self.assertEqual(website['publisher']['@id'], org['@id'])
        self.assertNotIn('taxID', org)
        logo = self.client.get(urlsplit(org['logo']).path)
        self.assertEqual(logo.status_code, 200)
        logo.close()

    def test_transactional_urls_noindex(self):
        for path in ['/received', '/healthz', '/newsletter/confirm',
                     '/newsletter/unsubscribe', '/admin/messages']:
            with self.subTest(path=path):
                r = self.client.get(path)
                self.assertIn('noindex', r.headers.get('X-Robots-Tag', ''))
                if path.startswith('/newsletter'):
                    self.assertEqual(r.headers['Cache-Control'], 'no-store')
        for path in ['/api/contact', '/api/lab-request']:
            self.assertIn('noindex', self.client.post(path, json={}).headers['X-Robots-Tag'])
