// Keep the icon available when a cached page still has the previous header.
if (!document.querySelector('link[rel="icon"]')) {
  const icon = document.createElement('link');
  icon.rel = 'icon';
  icon.href = '/static/brand/favicon.svg';
  document.head.append(icon);
}
const form = document.querySelector('#contactForm');
const statusLine = form.querySelector('[role=status]');
const button = form.querySelector('button');
const inbox = form.dataset.inbox;
if (inbox) button.disabled = false;
form.addEventListener('submit', async event => {
  event.preventDefault();
  if (button.disabled) return;
  if (inbox) {
    const data = new FormData(form);
    const body = ['name', 'email', 'phone', 'organization', 'service']
      .filter(key => data.get(key))
      .map(key => key[0].toUpperCase() + key.slice(1) + ': ' + data.get(key))
      .concat('', data.get('message')).join('\r\n');
    const draft = 'mailto:' + inbox + '?subject=BmXII%20project%20inquiry&body=' + encodeURIComponent(body);
    if (draft.length > 1900) {
      statusLine.textContent = 'This draft is too long for an email link. Copy your details into an email to ' + inbox + '.';
    } else {
      statusLine.textContent = 'Finish sending in your email app. If it didn’t open, email ' + inbox + ' directly.';
      window.location.href = draft;
    }
    return;
  }
  button.disabled = true;
  statusLine.textContent = 'Sending your inquiry…';
  try {
    const response = await fetch(form.action, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(Object.fromEntries(new FormData(form)))
    });
    const data = await response.json();
    if (response.ok && data.success === true) {
      form.reset();
      statusLine.textContent = data.message;
    } else {
      statusLine.textContent = data.error || 'Please check your details and try again.';
    }
  } catch {
    statusLine.textContent = 'We couldn’t confirm receipt. Your details are still here. Please use the email link in the contact section.';
  } finally {
    button.disabled = false;
    statusLine.focus();
  }
});
