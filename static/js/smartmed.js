/* SmartMed AI – Global JS */

// ── Active nav auto-highlight ──────────────────────────
document.addEventListener('DOMContentLoaded', () => {

  // Smooth tooltip init for Bootstrap
  const tooltips = document.querySelectorAll('[data-bs-toggle="tooltip"]');
  tooltips.forEach(el => new bootstrap.Tooltip(el));

  // Stagger animation trigger (IntersectionObserver)
  const staggerSections = document.querySelectorAll('.stagger');
  if ('IntersectionObserver' in window) {
    const obs = new IntersectionObserver((entries) => {
      entries.forEach(e => {
        if (e.isIntersecting) {
          e.target.querySelectorAll(':scope > *').forEach(child => {
            child.style.animationPlayState = 'running';
          });
          obs.unobserve(e.target);
        }
      });
    }, { threshold: 0.15 });

    staggerSections.forEach(el => {
      el.querySelectorAll(':scope > *').forEach(child => {
        child.style.animationPlayState = 'paused';
      });
      obs.observe(el);
    });
  }

  // ── Doctor specialty filter ──────────────────────────
  const filterBtns = document.querySelectorAll('.filter-btn');
  const doctorCards = document.querySelectorAll('.doctor-card-wrap');

  filterBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      filterBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const specialty = btn.dataset.filter;
      doctorCards.forEach(card => {
        const match = specialty === 'all' || card.dataset.specialty === specialty;
        card.style.display = match ? '' : 'none';
      });
    });
  });

  // ── Role switcher on dashboard ───────────────────────
  const roleBtns = document.querySelectorAll('.role-btn');
  roleBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      roleBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
    });
  });

  // ── Chat input – auto resize ─────────────────────────
  const chatInput = document.getElementById('chatInput');
  if (chatInput) {
    chatInput.addEventListener('input', () => {
      chatInput.style.height = 'auto';
      chatInput.style.height = Math.min(chatInput.scrollHeight, 120) + 'px';
    });

    // Enter to send (Shift+Enter for new line)
    chatInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        document.getElementById('sendBtn')?.click();
      }
    });
  }

  // ── Chip click → fill chat input ────────────────────
  document.querySelectorAll('.chip').forEach(chip => {
    chip.addEventListener('click', () => {
      if (chatInput) {
        chatInput.value = chip.textContent.trim();
        chatInput.focus();
      }
    });
  });

  // ── Fake chat send (mock) ────────────────────────────
  const sendBtn = document.getElementById('sendBtn');
  const chatMessages = document.getElementById('chatMessages');
  if (sendBtn && chatMessages && chatInput) {
    sendBtn.addEventListener('click', () => {
      const text = chatInput.value.trim();
      if (!text) return;

      // User bubble
      const userBubble = createMsgBubble('user', text);
      chatMessages.appendChild(userBubble);
      chatInput.value = '';
      chatInput.style.height = 'auto';

      // Scroll to bottom
      chatMessages.scrollTop = chatMessages.scrollHeight;

      // Typing indicator
      const typing = document.createElement('div');
      typing.className = 'msg-bubble assistant fade-in';
      typing.id = 'typingIndicator';
      typing.innerHTML = `
        <div class="msg-avatar ai"><i class="bi bi-robot"></i></div>
        <div class="msg-content" style="display:flex;gap:.4rem;align-items:center;">
          <span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>
        </div>`;
      chatMessages.appendChild(typing);
      chatMessages.scrollTop = chatMessages.scrollHeight;

      // Simulated response
      setTimeout(() => {
        typing.remove();
        const responses = [
          "Based on your query, I recommend consulting a specialist. Would you like me to help book an appointment?",
          "That's a great question. Medical research suggests monitoring your symptoms and maintaining a healthy lifestyle.",
          "I understand your concern. Please note that I provide general health information — always consult your doctor for personalized advice.",
          "According to recent medical guidelines, the best approach would be to schedule a comprehensive check-up.",
        ];
        const reply = responses[Math.floor(Math.random() * responses.length)];
        const aiBubble = createMsgBubble('assistant', reply, [
          { title: 'WHO Guidelines', url: '#' },
          { title: 'PubMed Reference', url: '#' },
        ]);
        chatMessages.appendChild(aiBubble);
        chatMessages.scrollTop = chatMessages.scrollHeight;
      }, 1800);
    });
  }

  function createMsgBubble(role, text, sources) {
    const now = new Date();
    const time = now.getHours().toString().padStart(2,'0') + ':' + now.getMinutes().toString().padStart(2,'0');
    const div = document.createElement('div');
    div.className = `msg-bubble ${role} fade-in`;

    let sourcesHtml = '';
    if (sources && sources.length) {
      sourcesHtml = `<div class="msg-sources">` +
        sources.map(s => `<a href="${s.url}" class="source-chip"><i class="bi bi-link-45deg"></i>${s.title}</a>`).join('') +
        `</div>`;
    }

    if (role === 'user') {
      div.innerHTML = `
        <div class="msg-avatar usr"><i class="bi bi-person-fill"></i></div>
        <div>
          <div class="msg-content">${text}</div>
          <div class="msg-time">${time}</div>
        </div>`;
    } else {
      div.innerHTML = `
        <div class="msg-avatar ai"><i class="bi bi-robot"></i></div>
        <div>
          <div class="msg-content">${text}${sourcesHtml}</div>
          <div class="msg-time">${time}</div>
        </div>`;
    }
    return div;
  }

});

// ── Typing dots CSS (injected) ───────────────────────────
const typingStyle = document.createElement('style');
typingStyle.textContent = `
  .typing-dot {
    width: 8px; height: 8px;
    background: var(--text-muted);
    border-radius: 50%;
    display: inline-block;
    animation: typingBounce .9s ease-in-out infinite;
  }
  .typing-dot:nth-child(2) { animation-delay: .15s; }
  .typing-dot:nth-child(3) { animation-delay: .3s; }
  @keyframes typingBounce {
    0%, 80%, 100% { transform: translateY(0); }
    40%           { transform: translateY(-8px); }
  }
`;
document.head.appendChild(typingStyle);
