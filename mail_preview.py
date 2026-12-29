"""Run a local form with delivery enabled only after SMTP accepts a test message."""
import getpass
import os
import smtplib
import sys
import tempfile
from pathlib import Path


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Open this script in a private Terminal window.")
    with tempfile.TemporaryDirectory(prefix='bmxii-mail-') as directory:
        os.environ.update(PYTHON_DOTENV_DISABLED='1', FLASK_SKIP_DOTENV='1',
                          DATABASE_URL='sqlite:///' + str(Path(directory) / 'preview.db'),
                          ADMIN_PASSWORD='', FLASK_SECRET_KEY='', SMTP_HOST='smtp.gmail.com',
                          SMTP_PORT='465')
        from app import app, db, notify, PUBLIC_EMAIL, INBOX
        from werkzeug.serving import make_server
        with app.app_context():
            db.create_all()
        sender = INBOX
        os.environ.update(SMTP_USER=sender, CONTACT_FROM=sender)
        print(f"BmXII contact form  |  {sender} → {INBOX}")
        print("This sends one test inquiry, then enables real delivery for this local session.")
        print("Enter a Google app password for this sender. Never enter your regular password.")
        print("Input is hidden. Press Return with no input to cancel.")
        with make_server('127.0.0.1', 5051, app) as server:
            while True:
                password = ''.join(getpass.getpass('Google app password > ').split())
                if not password:
                    return
                if len(password) != 16 or not password.isascii() or not password.isalnum():
                    print('Expected a 16-character app password.')
                    continue
                app.config['SMTP_PASSWORD'] = password
                try:
                    notify(dict(name='BmXII delivery test', email=PUBLIC_EMAIL,
                                service='Website contact form',
                                message='Test only. Please confirm this email arrived in the admin inbox.'), progress=print)
                except smtplib.SMTPAuthenticationError as exc:
                    print(f'Google sign-in failed (SMTP {exc.smtp_code}). No message submitted.')
                    if exc.smtp_code == 535:
                        print('Check the Google account and its app password.')
                    return
                except (OSError, smtplib.SMTPException) as exc:
                    print('Delivery could not be confirmed.', type(exc).__name__, getattr(exc, 'smtp_code', ''))
                    return
                break
            print('Google accepted the test email. Check the admin inbox for receipt.')
            print('Local test database is temporary. Keep this window open to test the form.')
            print('http://127.0.0.1:5051/#consultation')
            import webbrowser
            webbrowser.open('http://127.0.0.1:5051/#consultation')
            server.serve_forever()


if __name__ == '__main__':
    main()
