document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('form[data-confirm]').forEach((form) => {
    form.addEventListener('submit', (event) => {
      if (!window.confirm(form.dataset.confirm || 'Lanjutkan tindakan ini?')) event.preventDefault();
    });
  });
  document.querySelectorAll('.flash').forEach((flash) => {
    window.setTimeout(() => flash.classList.add('fade-out'), 5000);
  });
});

// Real-time chat handling: AJAX sending + polling updates
(() => {
  const box = document.getElementById('chatMessages');
  if (!box) return;

  const me = Number(box.dataset.me);
  let lastId = Math.max(
    0,
    ...Array.from(box.querySelectorAll('[data-message-id]')).map((el) => Number(el.dataset.messageId) || 0)
  );

  function scrollToBottom(smooth = false) {
    if (smooth) {
      box.scrollTo({ top: box.scrollHeight, behavior: 'smooth' });
    } else {
      box.scrollTop = box.scrollHeight;
    }
  }

  function appendMessage(m) {
    if (box.querySelector(`[data-message-id="${m.id}"]`)) return;
    lastId = Math.max(lastId, m.id);

    const emptyHint = document.getElementById('chatEmptyCallout');
    if (emptyHint) emptyHint.remove();

    const line = document.createElement('div');
    line.className = 'message-line' + (m.sender_id === me ? ' mine' : '');
    line.dataset.messageId = m.id;

    const bubble = document.createElement('div');
    bubble.className = 'message-bubble';

    const bodySpan = document.createElement('span');
    bodySpan.className = 'bubble-body';
    bodySpan.textContent = m.body;

    const time = document.createElement('small');
    time.className = 'bubble-time';
    time.textContent = m.time;

    bubble.append(bodySpan, time);
    line.append(bubble);

    const anchor = document.getElementById('latest');
    box.insertBefore(line, anchor);
    scrollToBottom(true);
  }

  async function poll() {
    try {
      const response = await fetch(`${box.dataset.updates}?after=${lastId}`, {
        headers: { 'X-Requested-With': 'fetch' },
      });
      if (!response.ok) return;
      const rows = await response.json();
      if (Array.isArray(rows)) {
        for (const m of rows) {
          appendMessage(m);
        }
      }
    } catch (_e) {}
  }

  // Handle AJAX message submit
  const form = document.getElementById('chatComposeForm');
  const input = document.getElementById('chatInput');
  const sendBtn = document.getElementById('sendBtn');

  if (form && input) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      if (text.length > 2000) {
        alert('Pesan maksimal 2000 karakter.');
        return;
      }

      const originalBtnText = sendBtn ? sendBtn.innerHTML : '';
      if (sendBtn) {
        sendBtn.disabled = true;
      }

      try {
        const formData = new FormData(form);
        const response = await fetch(form.action, {
          method: 'POST',
          body: formData,
          headers: {
            'X-Requested-With': 'fetch',
            Accept: 'application/json',
          },
        });

        if (response.ok) {
          const data = await response.json();
          if (data && data.success && data.message) {
            appendMessage(data.message);
            input.value = '';
            input.focus();
          }
        } else {
          // If server returns error JSON, show it, else fallback to standard submit
          const errData = await response.json().catch(() => null);
          if (errData && errData.error) {
            alert(errData.error);
          } else {
            form.submit();
          }
        }
      } catch (_err) {
        // Network fallback
        form.submit();
      } finally {
        if (sendBtn) {
          sendBtn.disabled = false;
          sendBtn.innerHTML = originalBtnText;
        }
      }
    });

    // Mobile keyboard comfort: scroll down on focus
    input.addEventListener('focus', () => {
      setTimeout(() => scrollToBottom(true), 300);
    });
  }

  // Initial scroll and start polling
  scrollToBottom(false);
  window.addEventListener('load', () => scrollToBottom(false));
  setInterval(poll, 2500);
})();

