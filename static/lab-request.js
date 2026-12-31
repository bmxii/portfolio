// Dedicated Lab intake; no newsletter subscription or automatic admission.
const labRequestForm = document.querySelector('#labRequestForm');
if (labRequestForm) {
  const status = labRequestForm.querySelector('[role=status]');
  const submit = labRequestForm.querySelector('button[type=submit]');
  labRequestForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (submit.disabled) return;
    submit.disabled = true;
    status.textContent = 'Sending your Lab request…';
    try {
      const response = await fetch(labRequestForm.action, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(Object.fromEntries(new FormData(labRequestForm)))
      });
      const data = await response.json();
      if (response.ok && data.success === true) {
        labRequestForm.reset();
        status.textContent = data.message;
      } else {
        status.textContent = data.error || 'Please check your details and try again.';
      }
    } catch {
      status.textContent = 'We could not confirm receipt. Your details remain here. Please contact BMXII directly before trying again.';
    } finally {
      submit.disabled = false;
      status.focus();
    }
  });
}
