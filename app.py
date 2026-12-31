import os
import re
import smtplib
import ssl
import secrets
from xml.etree import ElementTree as ET
import google_mail
from portfolio_content import PROJECTS, SERVICES, PROCESS
from email.message import EmailMessage
from dotenv import load_dotenv
from flask import abort, g, redirect, session, url_for
from sqlalchemy.exc import SQLAlchemyError

from datetime import datetime, timezone
from flask import Flask, Response, render_template, request, jsonify, make_response
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

load_dotenv()

# Configure app for SQLAlchemy with environment-based database URL
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL') or 'sqlite:///messages.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False


app.config.update(
    MAX_CONTENT_LENGTH=65536,
    SECRET_KEY=os.getenv('FLASK_SECRET_KEY'),
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SEND_FILE_MAX_AGE_DEFAULT=86400,
    SESSION_COOKIE_SAMESITE='Strict',
    SQLALCHEMY_ENGINE_OPTIONS={'hide_parameters': True, 'pool_pre_ping': True},
)
db = SQLAlchemy(app)
migrate = Migrate(app, db)
PUBLIC_SITE_URL = "https://bmxii.org"
app.jinja_env.globals["PUBLIC_SITE_URL"] = PUBLIC_SITE_URL


@app.before_request
def security_context():
    # A fresh nonce lets the newsletter's small inline script run while
    # preventing arbitrary inline JavaScript.
    g.csp_nonce = secrets.token_urlsafe(24)
    # Reject cross-site browser form posts. This does not replace
    # the relay's server-side input checks and abuse throttling.
    if request.method == 'POST' and request.headers.get('Sec-Fetch-Site') == 'cross-site':
        abort(403)


@app.after_request
def protect_response(response):
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'DENY')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    response.headers.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
    # HTTP clients ignore HSTS. Do not include subdomains or preload without
    # independently checking the other services on the domain.
    if request.is_secure or os.getenv('RENDER') == 'true':
        response.headers.setdefault('Strict-Transport-Security', 'max-age=15552000')
    if response.mimetype == 'text/html':
        response.headers.setdefault('Content-Security-Policy',
            "default-src 'none'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; "
            "frame-src 'none'; form-action 'self'; "
            f"script-src 'self' 'nonce-{g.csp_nonce}'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "font-src 'self'; connect-src 'self'")
        response.headers.setdefault('Cache-Control', 'no-cache')
    if request.path.startswith(('/admin/', '/newsletter/', '/api/')) or request.method not in ('GET', 'HEAD'):
        response.headers['Cache-Control'] = 'no-store'
    if request.path.startswith(('/admin/', '/api/', '/newsletter/')) or request.path in ('/received', '/healthz'):
        response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    return response


@app.get('/robots.txt')
def robots():
    return Response(
        f"User-agent: *\nAllow: /\nSitemap: {PUBLIC_SITE_URL}/sitemap.xml\n",
        mimetype='text/plain')


@app.get('/sitemap.xml')
def sitemap():
    # Derive public content URLs from the catalogs used by the routes.
    # Do not enumerate action, staff, or API endpoints.
    paths = [url_for('index'), url_for('lab')]
    paths.extend(url_for('service_detail', slug=slug) for slug in SERVICES)
    paths.extend(url_for('project_detail', slug=slug) for slug in PROJECTS)
    paths.append(url_for('privacy'))
    root = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for path in paths:
        ET.SubElement(ET.SubElement(root, 'url'), 'loc').text = PUBLIC_SITE_URL + path
    return Response(ET.tostring(root, encoding='utf-8', xml_declaration=True),
                    mimetype='application/xml')


@app.get('/healthz')
def healthz():
    # Process readiness only. Does not send email, query personal data,
    # or reveal credentials, software versions or provider details.
    response = jsonify(status='ok')
    response.headers['Cache-Control'] = 'no-store'
    return response

# Message model for storing contact form submissions
class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(40))
    organization = db.Column(db.String(200))
    service = db.Column(db.String(120))
    message = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

@app.get('/favicon.ico')
def favicon():
    return app.send_static_file('brand/favicon.ico')


def store_ready():
    return os.getenv('RENDER') != 'true' or os.getenv('CONTACT_STORE_READY') == '1'


def draft_only():
    if os.getenv('CONTACT_DELIVERY') == 'google':
        return not google_mail.enabled()
    return not store_ready() or (os.getenv('RENDER') == 'true' and
                                 os.getenv('CONTACT_DELIVERY') != 'smtp')


@app.route('/')
def index():
    return render_template('index.html', public_email=PUBLIC_EMAIL, inbox=INBOX,
                           draft=draft_only(), newsletter_enabled=newsletter_enabled(),
                           selected_projects=list(PROJECTS.items()), process=PROCESS)


@app.get('/lab')
def lab():
    return render_template('lab.html', lab_draft=draft_only(), inbox=INBOX,
                           lab_request_types=LAB_REQUEST_TYPES, lab_areas=LAB_AREAS)


@app.get('/projects/<slug>')
def project_detail(slug):
    project = PROJECTS.get(slug)
    if project is None:
        abort(404)
    return render_template('project.html', project=project, slug=slug)


@app.get('/services/<slug>')
def service_detail(slug):
    service = SERVICES.get(slug)
    if service is None:
        abort(404)
    selected_projects = [(key, PROJECTS[key]) for key in service['projects']]
    return render_template('service.html', service=service, slug=slug,
                           selected_projects=selected_projects)


def newsletter_enabled():
    # Only show consent once the relay subscription flow is ready and approved.
    return google_mail.enabled() and os.getenv('CONTACT_NEWSLETTER_ENABLED') == '1'

PUBLIC_EMAIL = "gabriel@bmxii.org"
INBOX = 'admin@bmxii.online'


def notify(values, *, progress=None, reference=None):
    """Notify the business only. Never use visitor input as the recipient."""
    host = os.getenv('SMTP_HOST')
    sender = os.getenv('CONTACT_FROM')
    if not host or not sender:
        app.logger.warning('Contact email disabled. Inquiry stored in admin inbox.')
        return False
    reference = reference or secrets.token_hex(5)
    mail = EmailMessage()
    mail['Subject'] = f'New BmXII project inquiry [{reference}]'
    mail['From'] = sender
    mail['To'] = INBOX
    mail['Reply-To'] = values['email']
    details = [f'{key.title()}: {value}' for key, value in values.items()
               if key != 'message' and value]
    mail.set_content('\n'.join(['BmXII website inquiry', '', *details, '', 'Message', values['message']]))
    port = int(os.getenv('SMTP_PORT') or 587)
    ports = [port]
    if host == 'smtp.gmail.com' and port in (465, 587):
        ports.append(587 if port == 465 else 465)
    context = ssl.create_default_context()
    for candidate in ports:
        smtp = None
        can_retry = True
        try:
            if progress:
                progress(f'Connecting securely on port {candidate}…')
            if candidate == 465:
                smtp = smtplib.SMTP_SSL(host, candidate, timeout=20, context=context)
            else:
                smtp = smtplib.SMTP(host, candidate, timeout=20)
                smtp.starttls(context=context)
            if os.getenv('SMTP_USER'):
                if progress:
                    progress('Signing in…')
                user = os.environ['SMTP_USER']
                password = app.config.get('SMTP_PASSWORD') or os.environ['SMTP_PASSWORD']
                if host == 'smtp.gmail.com':
                    # Preserve the first SMTP reply. login() can try another
                    # mechanism after rejection and lose the original error.
                    smtp.ehlo()
                    if 'PLAIN' not in smtp.esmtp_features.get('auth', '').split():
                        raise smtplib.SMTPNotSupportedError('No compatible sign-in method')
                    can_retry = False
                    smtp.auth('PLAIN', lambda challenge=None: f'\0{user}\0{password}')
                else:
                    smtp.login(user, password)
            if progress:
                progress('Submitting message…')
            # A lost response after DATA can mean acceptance. Never retry submission.
            can_retry = False
            smtp.send_message(mail)
            try:
                smtp.quit()
            except OSError:
                pass  # The server already acknowledged the message.
            return True
        except (smtplib.SMTPServerDisconnected, TimeoutError, ConnectionError):
            if not can_retry or candidate == ports[-1]:
                raise
            if progress:
                progress('Disconnected before submission. Trying the other secure port.')
        finally:
            if smtp is not None:
                smtp.close()


LAB_REQUEST_TYPES = (
    'Engineering or development collaboration',
    'Research partnership',
    'Volunteer contribution',
    'Lab membership request',
)
LAB_AREAS = (
    'E-Architecture and building systems',
    'Electrical engineering and hardware prototyping',
    'Energy systems and Secunit research',
    'Blockchain, Electrical Hashes and NFT research',
    'Software and application development',
    'AI integration, neural networks and data analysis',
    'Other interdisciplinary research',
)


@app.post('/api/lab-request')
@app.post('/api/contact')
def contact():
    is_lab = request.path == '/api/lab-request'
    def reply(text, code=200):
        if request.is_json:
            if code == 200:
                return jsonify(success=True, message=text)
            return jsonify(error=text), code
        if code == 200:
            return redirect(url_for('received'), 303)
        if is_lab:
            return render_template('lab.html', lab_draft=draft_only(), inbox=INBOX,
                                   lab_request_types=LAB_REQUEST_TYPES, lab_areas=LAB_AREAS,
                                   lab_result=text), code
        return render_template('index.html', public_email=PUBLIC_EMAIL, inbox=INBOX,
                               draft=draft_only(), newsletter_enabled=newsletter_enabled(), result=text,
                               selected_projects=list(PROJECTS.items()), process=PROCESS), code

    if draft_only():
        return reply(f'Online submission unavailable. Please email {INBOX} directly.', 503)
    data = request.get_json(silent=True) if request.is_json else request.form
    if not isinstance(data, dict) or data.get('website'):
        return reply('Invalid request.', 400)
    values = {}
    for key, limit in [('name', 120), ('email', 120), ('phone', 40),
                       ('organization', 200), ('service', 120), ('message', 5000)]:
        raw = data.get(key, '')
        if not isinstance(raw, str) or len(raw.strip()) > limit or '\x00' in raw:
            return reply(f'Check the {key} field. Maximum length is {limit}.', 400)
        values[key] = raw.strip()
    if len(values['name']) < 2:
        return reply('Please enter your full name.', 400)
    if not re.fullmatch(r"[A-Za-z0-9_.+'%-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", values['email']):
        return reply('Please enter a valid email address.', 400)
    if len(values['message']) < 10:
        return reply('Please include at least 10 characters about your project.', 400)
    if is_lab:
        request_type = data.get('request_type', '')
        area = data.get('research_area', '')
        expertise = data.get('expertise', '')
        portfolio = data.get('portfolio', '')
        if request_type not in LAB_REQUEST_TYPES or area not in LAB_AREAS:
            return reply('Choose a valid request type and research area.', 400)
        if not isinstance(expertise, str) or not 2 <= len(expertise.strip()) <= 120 or any(c in expertise for c in '\r\n\x00'):
            return reply('Please provide your professional discipline or area of expertise.', 400)
        if not isinstance(portfolio, str) or len(portfolio.strip()) > 250 or any(c in portfolio for c in '\r\n\x00'):
            return reply('Check the optional portfolio link.', 400)
        portfolio = portfolio.strip()
        if portfolio and not re.fullmatch(r'https://[^\s]+', portfolio):
            return reply('Please use an HTTPS portfolio or professional profile link.', 400)
        if data.get('acknowledge') != 'on':
            return reply('Please acknowledge that your request is subject to review.', 400)
        if len(values['message']) > 3500:
            return reply('Please limit your statement to 3,500 characters.', 400)
        values['service'] = 'BMXII Lab: ' + request_type
        details = [
            'Request type: ' + request_type,
            'Research area: ' + area,
            'Professional discipline: ' + expertise.strip(),
        ]
        if portfolio:
            details.append('Portfolio (applicant-provided link): ' + portfolio)
        values['message'] = '\n'.join(details + ['', 'Statement of interest:', values['message']])
    if google_mail.enabled():
        if not is_lab and newsletter_enabled() and data.get('newsletter') == 'on':
            values['newsletter'] = True
        reference = secrets.token_hex(5)
        try:
            if google_mail.submit(values, reference):
                return reply('Thank you. Your Lab request was sent to BmXII for review.' if is_lab else 'Thank you. Your inquiry was sent to BmXII.')
        except Exception as exc:
            app.logger.warning('Google relay %s unconfirmed (%s)', reference, type(exc).__name__)
        return reply(f'We couldn’t confirm delivery. Please contact {INBOX} directly with reference {reference}.', 503)
    try:
        db.session.add(Message(**values))
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.error('Inquiry storage failed. Check connectivity and migrations.')
        return reply(f'We couldn’t save this inquiry. Please email {PUBLIC_EMAIL}.', 503)
    reference = secrets.token_hex(5)
    try:
        accepted = notify(values, reference=reference)
    except Exception as exc:
        accepted = False
        app.logger.error('Inquiry %s saved. SMTP unconfirmed (%s, code %s).',
                         reference, type(exc).__name__, getattr(exc, 'smtp_code', '-'))
    if not accepted:
        text = (f'Your inquiry was saved, but we couldn’t confirm the email notification. '
                f'For direct contact, email {PUBLIC_EMAIL}. Please don’t submit the form again.')
        if request.is_json:
            return jsonify(success=True, notification='unconfirmed', message=text)
        return text, 200
    app.logger.info('Inquiry %s accepted by SMTP server.', reference)
    return reply('Thank you. We received your inquiry.')


@app.route('/newsletter/<action>', methods=['GET', 'POST'])
def newsletter(action):
    if action not in ('confirm', 'unsubscribe'):
        abort(404)
    outcome = None
    unsubscribe = None
    if request.method == 'POST':
        token = request.form.get('token', '')
        if not re.fullmatch(r'[0-9a-f]{64}', token):
            outcome = 'invalid'
        else:
            try:
                result = google_mail.newsletter_action(action, token)
                outcome = result['status']
                unsubscribe = result.get('unsubscribe_token')
            except Exception:
                outcome = 'retry'
    response = make_response(render_template('newsletter.html', action=action,
        outcome=outcome, unsubscribe=unsubscribe))
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    return response


@app.get('/privacy')
def privacy():
    return render_template('privacy.html')


@app.get('/received')
def received():
    return '<p>Thank you. We received your inquiry.</p><a href="/">Return to BmXII</a>'


@app.route('/admin/messages', methods=['GET', 'POST'])
def admin_messages():
    password = os.getenv('ADMIN_PASSWORD')
    if not store_ready() or not password or not app.secret_key:
        abort(404)
    if request.method == 'POST':
        if not secrets.compare_digest(request.form.get('password', '').encode(), password.encode()):
            abort(403)
        session.clear()
        session['admin_logged_in'] = True
        return redirect(url_for('admin_messages'))
    if not session.get('admin_logged_in'):
        return '<form method="post"><label>Admin password <input type="password" name="password" required></label><button>Sign in</button></form>'
    messages = Message.query.order_by(Message.timestamp.desc()).all()
    return render_template('admin_messages.html', messages=messages, show_logout=True), 200, {'Cache-Control': 'no-store'}


@app.post('/admin/logout')
def admin_logout():
    session.clear()
    return redirect(url_for('index'))
