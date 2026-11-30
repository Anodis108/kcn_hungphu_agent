(function () {
  'use strict';
  let markdownRenderer = null;
  const histories = {};
  const PALETTE = ['#1f5c4f', '#c2410c', '#2563eb', '#d97706', '#7c3aed', '#059669', '#dc2626', '#0891b2', '#4f46e5', '#ea580c'];
  const isEnabled = () => localStorage.getItem('compare_mode') === '1';

  function syncUI() {
    const on = isEnabled(), btn = document.getElementById('btn-compare'), list = document.getElementById('messages-list');
    if (btn) btn.classList.toggle('active', on);
    if (list) list.classList.toggle('compare-on', on);
  }

  function scrollToBottom() {
    const vp = document.getElementById('chat-viewport');
    if (vp) vp.scrollTop = vp.scrollHeight;
  }

  const renderMarkdown = (text) => typeof markdownRenderer === 'function' ? markdownRenderer(text) : (text || '');

  function createCol(titleText) {
    const colEl = document.createElement('div'), headEl = document.createElement('div'), bodyEl = document.createElement('div');
    colEl.className = 'compare-col';
    headEl.className = 'compare-col-head';
    headEl.innerHTML = `<strong>${titleText}</strong><span class="compare-metrics">đang chờ…</span>`;
    const metricsEl = headEl.querySelector('.compare-metrics');
    bodyEl.className = 'compare-col-body';
    colEl.append(headEl, bodyEl);

    const t0 = performance.now();
    let tFirst = null, finished = false;

    function markFirst() {
      if (tFirst === null) {
        tFirst = performance.now();
        metricsEl.textContent = `token đầu ${((tFirst - t0) / 1000).toFixed(1)}s`;
      }
    }

    function markDone(failed) {
      if (finished) return;
      finished = true;
      const tEnd = performance.now();
      const firstSec = ((tFirst !== null ? tFirst - t0 : tEnd - t0) / 1000).toFixed(1);
      const totalSec = ((tEnd - t0) / 1000).toFixed(1);
      const text = `token đầu ${firstSec}s · tổng ${totalSec}s`;
      metricsEl.className = `compare-metrics ${failed ? 'failed' : 'done'}`;
      metricsEl.textContent = failed ? `${text} · lỗi` : text;
    }

    return { el: colEl, body: bodyEl, markFirst, markDone };
  }

  function createRow() {
    const list = document.getElementById('messages-list'), row = document.createElement('div');
    row.className = 'compare-row';
    const agent = createCol('Agent LangGraph'), chatbot = createCol('Chatbot text-to-SQL');
    row.append(agent.el, chatbot.el);
    if (list) list.appendChild(row);
    return { agent, chatbot };
  }

  function drawChart(containerEl, chartVal) {
    if (typeof Chart === 'undefined' || !chartVal) return;
    const slot = document.createElement('div'), canvas = document.createElement('canvas');
    slot.className = 'chart-slot';
    canvas.style.maxHeight = '280px';
    slot.appendChild(canvas);
    containerEl.appendChild(slot);

    const isCirc = chartVal.type === 'pie' || chartVal.type === 'doughnut';
    const labels = chartVal.labels || [];
    const datasets = (chartVal.series || []).map((s, idx) => ({
      label: s.name || chartVal.title || '',
      data: s.data || [],
      backgroundColor: isCirc ? labels.map((_, i) => PALETTE[i % PALETTE.length]) : PALETTE[idx % PALETTE.length],
      borderColor: isCirc ? '#ffffff' : PALETTE[idx % PALETTE.length],
      borderWidth: 1,
    }));

    new Chart(canvas, {
      type: chartVal.type || 'bar',
      data: { labels, datasets },
      options: { responsive: true, plugins: { title: { display: !!chartVal.title, text: chartVal.title || '' } } },
    });
  }

  async function askChatbot(question, sessionId, col) {
    let failed = false, fullText = '', contentDiv = null, bubbleText = null;
    const key = sessionId || 'default';
    if (!histories[key]) histories[key] = [];

    function ensureMessage() {
      if (!contentDiv) {
        const item = document.createElement('div'), bubble = document.createElement('div');
        item.className = 'message-item assistant';
        contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        bubbleText = document.createElement('div');
        bubbleText.className = 'bubble-text';
        bubble.className = 'message-bubble';
        bubble.appendChild(bubbleText);
        contentDiv.appendChild(bubble);
        item.appendChild(contentDiv);
        col.body.appendChild(item);
      }
    }

    try {
      const res = await fetch('/api/chatbot/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: question, session_id: sessionId, history: histories[key].slice(-10) }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const reader = res.body.getReader(), decoder = new TextDecoder('utf-8');
      let buffer = '';
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop();

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed.startsWith('data: ')) continue;
          const dataStr = trimmed.slice(6).trim();
          if (!dataStr || dataStr === '[DONE]') continue;
          try {
            const ev = JSON.parse(dataStr);
            if (ev.type === 'TEXT_MESSAGE_CONTENT' && ev.delta) {
              col.markFirst(); fullText += ev.delta; ensureMessage();
              bubbleText.innerHTML = renderMarkdown(fullText); scrollToBottom();
            } else if (ev.type === 'CUSTOM' && ev.name === 'chart' && ev.value) {
              ensureMessage(); drawChart(contentDiv, ev.value); scrollToBottom();
            } else if (ev.type === 'RUN_ERROR') {
              failed = true; col.markFirst(); ensureMessage();
              fullText += (fullText ? '\n\n' : '') + '⚠️ ' + (ev.error || 'Lỗi xử lý');
              bubbleText.innerHTML = renderMarkdown(fullText); scrollToBottom();
            }
          } catch (e) {
            console.error('Lỗi parse SSE chatbot:', e);
          }
        }
      }
    } catch (err) {
      failed = true; col.markFirst(); ensureMessage();
      fullText = 'Lỗi kết nối chatbot: ' + (err.message || 'Không thể kết nối.');
      bubbleText.innerHTML = renderMarkdown(fullText);
    } finally {
      col.markDone(failed);
      if (!failed && fullText) {
        histories[key].push({ role: 'user', content: question }, { role: 'assistant', content: fullText });
        while (histories[key].length > 10) histories[key].shift();
      }
      scrollToBottom();
    }
  }

  function init() {
    const btn = document.getElementById('btn-compare');
    if (btn) btn.addEventListener('click', () => {
      localStorage.setItem('compare_mode', isEnabled() ? '0' : '1');
      syncUI();
    });
    syncUI();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  window.ChatCompare = {
    enabled: isEnabled,
    createRow: createRow,
    askChatbot: askChatbot,
    setRenderer: (fn) => { markdownRenderer = fn; },
  };
})();
