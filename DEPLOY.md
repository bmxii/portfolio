# BmXII website release

1. Verify the GitHub repository and branch linked to the existing bmxii.org Render service. Keep the old deployment available for rollback. Back up the active database before upgrading. Do not push local Git history to a new repository. Earlier commits include environment and message files. Rotate previously committed credentials and review repository access and historical data exposure before release.
2. Set DATABASE_URL to persistent storage. Configure fresh ADMIN_PASSWORD and FLASK_SECRET_KEY values in Render. Without both, the HTTPS admin inbox at /admin/messages stays disabled. The old URL secret is no longer required.
3. Configure CONTACT_FROM, SMTP_HOST, SMTP_PORT (465 for implicit TLS or 587 for STARTTLS), SMTP_USER and SMTP_PASSWORD using a sender authorized by the business. The free Render service blocks SMTP. Use an approved SMTP-capable plan or configure an HTTPS mail integration before launch. Public inquiries go to gabriel@bmxii.org. Form alerts go to admin@bmxii.online. Failed notifications are logged without the inquiry body and are not retried. Check the inbox directly.
4. Install requirements.txt and run python -m unittest test_site in isolation. Run flask --app app db current against the intended database. For a fresh database or migration 3a86b4a0a10a run flask --app app db upgrade once before starting gunicorn app:app. On the existing single-instance Render service, keep the configured gunicorn app:app start command. gunicorn.conf.py runs the upgrade before workers start and rejects missing or ephemeral database configuration. The Procfile includes both commands for non-Render deployments. If an existing table is unversioned, reconcile its schema before upgrading.
5. Verify the public page, submit an authorized test inquiry, check the inbox and email delivery, and test logout. If necessary roll back application code while keeping the nullable column and preserving new inquiries.

## Production email fallback

On Render the site opens an email draft to admin@bmxii.online until persistent PostgreSQL migrations succeed and CONTACT_DELIVERY=smtp is explicitly enabled on an SMTP-capable instance with verified credentials. Without both conditions, contact POST requests return 503. The visitor sends the inquiry in their mail client. No draft is saved by the website.

## Google mail delivery on free Render

Use the private Google Apps Script project owned by admin@bmxii.online. Paste Contact.gs into Code.gs and set CONTACT_RELAY_KEY in Project Settings → Script Properties to a fresh random secret of at least 40 characters. Never put this value in source or chat. Deploy as a web app executing as the owner, accessible to Anyone so Render can POST. The script checks its private key before sending to the fixed business address. If the organization prohibits this access, keep the current draft mode.

On the bmxii-portfolio service, set CONTACT_RELAY_URL to the Google deployment /exec URL, CONTACT_RELAY_KEY to the same private value and CONTACT_DELIVERY to google. Save and deploy together. Google mode sends directly through MailApp, bypassing database storage. If delivery is unconfirmed the form preserves its contents. Remove CONTACT_DELIVERY to restore visitor-sent drafts. Confirm email receipt and local sync with an authorized test.
