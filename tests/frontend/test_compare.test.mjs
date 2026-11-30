/**
 * Unit & Integration Tests for Compare Mode (Frontend)
 * Targets:
 *   - frontend/compare.js
 *   - frontend/app.js
 *   - frontend/index.html
 *   - frontend/style.css
 *
 * Covers Acceptance Criteria 1 to 7 without external dependencies (node:test + node:assert).
 */

import test, { describe, it, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, '../..');

const COMPARE_JS_PATH = path.join(ROOT_DIR, 'frontend/compare.js');
const APP_JS_PATH = path.join(ROOT_DIR, 'frontend/app.js');
const INDEX_HTML_PATH = path.join(ROOT_DIR, 'frontend/index.html');
const STYLE_CSS_PATH = path.join(ROOT_DIR, 'frontend/style.css');

const compareJsSource = fs.readFileSync(COMPARE_JS_PATH, 'utf8');
const appJsSource = fs.readFileSync(APP_JS_PATH, 'utf8');
const indexHtmlSource = fs.readFileSync(INDEX_HTML_PATH, 'utf8');
const styleCssSource = fs.readFileSync(STYLE_CSS_PATH, 'utf8');

// ----------------------------------------------------------------------------
// Lightweight JSDOM-free DOM simulation for Node VM
// ----------------------------------------------------------------------------

class MockClassList {
  constructor(el) {
    this.el = el;
    this.set = new Set();
  }

  toggle(cls, force) {
    const shouldAdd = force !== undefined ? !!force : !this.set.has(cls);
    if (shouldAdd) {
      this.set.add(cls);
    } else {
      this.set.delete(cls);
    }
    this.el._className = Array.from(this.set).join(' ');
    return shouldAdd;
  }

  add(...clss) {
    for (const c of clss) this.set.add(c);
    this.el._className = Array.from(this.set).join(' ');
  }

  remove(...clss) {
    for (const c of clss) this.set.delete(c);
    this.el._className = Array.from(this.set).join(' ');
  }

  contains(cls) {
    return this.set.has(cls);
  }
}

class MockElement {
  constructor(tagName) {
    this.tagName = (tagName || 'DIV').toUpperCase();
    this.children = [];
    this.parentNode = null;
    this.style = {};
    this.listeners = {};
    this._className = '';
    this.classList = new MockClassList(this);
    this._textContent = '';
    this._innerHTML = '';
  }

  get className() {
    return this._className;
  }

  set className(val) {
    this._className = val || '';
    this.classList.set = new Set(this._className.split(/\s+/).filter(Boolean));
  }

  get textContent() {
    return this._textContent;
  }

  set textContent(val) {
    this._textContent = String(val);
  }

  get innerHTML() {
    return this._innerHTML;
  }

  set innerHTML(val) {
    this._innerHTML = String(val);
    // Parse col header markup: <strong>Title</strong><span class="compare-metrics">text</span>
    if (val.includes('<strong>') && val.includes('compare-metrics')) {
      const strongMatch = val.match(/<strong>(.*?)<\/strong>/);
      const metricsMatch = val.match(/<span class="compare-metrics">(.*?)<\/span>/);

      const strongEl = new MockElement('strong');
      strongEl.textContent = strongMatch ? strongMatch[1] : '';

      const metricsEl = new MockElement('span');
      metricsEl.className = 'compare-metrics';
      metricsEl.textContent = metricsMatch ? metricsMatch[1] : '';

      this.children = [strongEl, metricsEl];
      strongEl.parentNode = this;
      metricsEl.parentNode = this;
    }
  }

  append(...nodes) {
    for (const n of nodes) {
      this.appendChild(n);
    }
  }

  appendChild(node) {
    this.children.push(node);
    node.parentNode = this;
    return node;
  }

  addEventListener(event, fn) {
    if (!this.listeners[event]) this.listeners[event] = [];
    this.listeners[event].push(fn);
  }

  dispatchEvent(event) {
    const list = this.listeners[event.type || event] || [];
    for (const fn of list) {
      fn(typeof event === 'string' ? { type: event, target: this } : event);
    }
  }

  querySelector(selector) {
    return this._findChild((n) => {
      if (selector.startsWith('.')) {
        return n.classList.contains(selector.slice(1));
      }
      return n.tagName.toLowerCase() === selector.toLowerCase();
    });
  }

  querySelectorAll(selector) {
    const results = [];
    this._findChildren((n) => {
      if (selector.startsWith('.')) {
        return n.classList.contains(selector.slice(1));
      }
      return n.tagName.toLowerCase() === selector.toLowerCase();
    }, results);
    return results;
  }

  _findChild(predicate) {
    for (const child of this.children) {
      if (predicate(child)) return child;
      const sub = child._findChild?.(predicate);
      if (sub) return sub;
    }
    return null;
  }

  _findChildren(predicate, out) {
    for (const child of this.children) {
      if (predicate(child)) out.push(child);
      child._findChildren?.(predicate, out);
    }
  }
}

function createMockEnv(initialLocalStorage = {}) {
  const store = { ...initialLocalStorage };

  const localStorage = {
    getItem: (k) => (k in store ? store[k] : null),
    setItem: (k, v) => { store[k] = String(v); },
    removeItem: (k) => { delete store[k]; },
    clear: () => { for (const k in store) delete store[k]; },
  };

  const elementsById = {
    'btn-compare': new MockElement('button'),
    'messages-list': new MockElement('div'),
    'chat-viewport': new MockElement('div'),
  };

  elementsById['btn-compare'].id = 'btn-compare';
  elementsById['messages-list'].id = 'messages-list';
  elementsById['chat-viewport'].id = 'chat-viewport';

  const document = {
    readyState: 'complete',
    getElementById: (id) => elementsById[id] || null,
    createElement: (tag) => new MockElement(tag),
    addEventListener: () => {},
  };

  let simulatedTime = 1000;
  const performance = {
    now: () => simulatedTime,
    advance: (ms) => { simulatedTime += ms; },
  };

  const fetchCalls = [];
  let fetchHandler = async () => ({
    ok: true,
    status: 200,
    body: {
      getReader: () => ({
        async read() {
          return { done: true, value: undefined };
        },
      }),
    },
  });

  const fetch = async (url, opts) => {
    fetchCalls.push({ url, opts });
    return fetchHandler(url, opts);
  };

  const chartCalls = [];
  class MockChart {
    constructor(canvas, config) {
      this.canvas = canvas;
      this.config = config;
      chartCalls.push({ canvas, config });
    }
  }

  const context = {
    localStorage,
    document,
    performance,
    fetch,
    TextDecoder,
    TextEncoder,
    Chart: MockChart,
    console,
    setTimeout,
    clearTimeout,
  };
  context.window = context;

  vm.createContext(context);
  vm.runInContext(compareJsSource, context);

  return {
    window: context.window,
    ChatCompare: context.window.ChatCompare,
    document,
    elementsById,
    localStorage,
    performance,
    fetchCalls,
    chartCalls,
    setFetchHandler: (fn) => { fetchHandler = fn; },
    MockChart,
    context,
  };
}

function buildSsePayload(events) {
  const text = events.map((e) => `data: ${JSON.stringify(e)}\n\n`).join('') + 'data: [DONE]\n\n';
  const encoded = new TextEncoder().encode(text);
  let readDone = false;
  return {
    ok: true,
    status: 200,
    body: {
      getReader: () => ({
        async read() {
          if (readDone) return { done: true, value: undefined };
          readDone = true;
          return { done: false, value: encoded };
        },
      }),
    },
  };
}

// ----------------------------------------------------------------------------
// Test Suites
// ----------------------------------------------------------------------------

describe('AC1: Single input & 2-column compare row', () => {
  it('AC1.1 - index.html has exactly 1 input area (#question-input) and #btn-compare', () => {
    const inputMatches = indexHtmlSource.match(/id=["']question-input["']/g);
    assert.strictEqual(inputMatches?.length, 1, 'Phải có duy nhất 1 ô nhập câu hỏi #question-input');

    const btnMatches = indexHtmlSource.match(/id=["']btn-compare["']/g);
    assert.strictEqual(btnMatches?.length, 1, 'Phải có nút #btn-compare');
  });

  it('AC1.2 - index.html loads compare.js before app.js', () => {
    const compareIdx = indexHtmlSource.indexOf('src="compare.js"');
    const appIdx = indexHtmlSource.indexOf('src="app.js"');
    assert.ok(compareIdx > -1, 'index.html phải có thẻ script compare.js');
    assert.ok(appIdx > -1, 'index.html phải có thẻ script app.js');
    assert.ok(compareIdx < appIdx, 'compare.js phải được nạp TRƯỚC app.js');
  });

  it('AC1.3 - ChatCompare.createRow() appends .compare-row with 2 .compare-col to #messages-list', () => {
    const env = createMockEnv({ compare_mode: '1' });
    const row = env.ChatCompare.createRow();

    assert.ok(row, 'createRow phải trả về object có agent và chatbot');
    assert.ok(row.agent && row.chatbot, 'phải có cả 2 thuộc tính agent và chatbot');

    const messagesList = env.elementsById['messages-list'];
    assert.strictEqual(messagesList.children.length, 1, '#messages-list phải chứa đúng 1 row');

    const rowEl = messagesList.children[0];
    assert.strictEqual(rowEl.className, 'compare-row');
    assert.strictEqual(rowEl.children.length, 2, '.compare-row phải chứa đúng 2 cột');
    assert.strictEqual(rowEl.children[0].className, 'compare-col');
    assert.strictEqual(rowEl.children[1].className, 'compare-col');
  });

  it('AC1.4 - Headers display "Agent LangGraph" and "Chatbot text-to-SQL"', () => {
    const env = createMockEnv({ compare_mode: '1' });
    const row = env.ChatCompare.createRow();

    const agentTitle = row.agent.el.querySelector('strong')?.textContent;
    const chatbotTitle = row.chatbot.el.querySelector('strong')?.textContent;

    assert.strictEqual(agentTitle, 'Agent LangGraph');
    assert.strictEqual(chatbotTitle, 'Chatbot text-to-SQL');
  });

  it('AC1.5 - app.js uses ChatCompare.createRow() when enabled and sets answerHost to cmpRow.agent.body', () => {
    assert.match(
      appJsSource,
      /ChatCompare\.enabled\(\)\s*\?\s*ChatCompare\.createRow\(\)\s*:\s*null/,
      'app.js phải gọi createRow khi ChatCompare.enabled() là true'
    );
    assert.match(
      appJsSource,
      /const answerHost\s*=\s*cmpRow\s*\?\s*cmpRow\.agent\.body\s*:\s*el\.messagesList/,
      'app.js phải hướng answerHost về cmpRow.agent.body'
    );
  });
});

describe('AC2: Header metrics and markDone status classes', () => {
  it('AC2.1 - Initial metrics state is "đang chờ…"', () => {
    const env = createMockEnv();
    const row = env.ChatCompare.createRow();
    const metricsEl = row.agent.el.querySelector('.compare-metrics');

    assert.strictEqual(metricsEl?.textContent, 'đang chờ…');
    assert.strictEqual(metricsEl?.className, 'compare-metrics');
  });

  it('AC2.2 - markFirst() formats elapsed time as "token đầu X.Xs" and is idempotent', () => {
    const env = createMockEnv();
    const row = env.ChatCompare.createRow();
    const metricsEl = row.agent.el.querySelector('.compare-metrics');

    env.performance.advance(1500); // 1.5s
    row.agent.markFirst();

    assert.strictEqual(metricsEl?.textContent, 'token đầu 1.5s');

    // Gọi lần 2 sau khi trôi thêm thời gian không được ghi đè tFirst
    env.performance.advance(2000);
    row.agent.markFirst();
    assert.strictEqual(metricsEl?.textContent, 'token đầu 1.5s');
  });

  it('AC2.3 - markDone(false) adds "done" class and sets format "token đầu X.Xs · tổng X.Xs"', () => {
    const env = createMockEnv();
    const row = env.ChatCompare.createRow();
    const metricsEl = row.agent.el.querySelector('.compare-metrics');

    env.performance.advance(800); // tFirst = 0.8s
    row.agent.markFirst();

    env.performance.advance(1400); // tEnd = 2.2s
    row.agent.markDone(false);

    assert.strictEqual(metricsEl?.className, 'compare-metrics done');
    assert.strictEqual(metricsEl?.textContent, 'token đầu 0.8s · tổng 2.2s');
  });

  it('AC2.4 - markDone(true) adds "failed" class and appends " · lỗi"', () => {
    const env = createMockEnv();
    const row = env.ChatCompare.createRow();
    const metricsEl = row.chatbot.el.querySelector('.compare-metrics');

    env.performance.advance(1200); // tFirst = 1.2s
    row.chatbot.markFirst();

    env.performance.advance(1800); // tEnd = 3.0s
    row.chatbot.markDone(true);

    assert.strictEqual(metricsEl?.className, 'compare-metrics failed');
    assert.strictEqual(metricsEl?.textContent, 'token đầu 1.2s · tổng 3.0s · lỗi');
  });

  it('AC2.5 - markDone() without prior markFirst() defaults firstSec to totalSec', () => {
    const env = createMockEnv();
    const row = env.ChatCompare.createRow();
    const metricsEl = row.agent.el.querySelector('.compare-metrics');

    env.performance.advance(2500); // 2.5s
    row.agent.markDone(false);

    assert.strictEqual(metricsEl?.className, 'compare-metrics done');
    assert.strictEqual(metricsEl?.textContent, 'token đầu 2.5s · tổng 2.5s');
  });

  it('AC2.6 - Calling markDone() multiple times is idempotent (finished guard)', () => {
    const env = createMockEnv();
    const row = env.ChatCompare.createRow();
    const metricsEl = row.agent.el.querySelector('.compare-metrics');

    env.performance.advance(1000);
    row.agent.markFirst();
    env.performance.advance(1000);
    row.agent.markDone(false);

    const firstResult = metricsEl?.textContent;
    const firstClass = metricsEl?.className;

    env.performance.advance(5000);
    row.agent.markDone(true); // Cố tình gọi lại với failed=true

    assert.strictEqual(metricsEl?.textContent, firstResult, 'Không bị ghi đè sau khi finished');
    assert.strictEqual(metricsEl?.className, firstClass, 'Không bị đổi class sau khi finished');
  });
});

describe('AC3: Compare toggle & disabled fallback behavior', () => {
  it('AC3.1 - isEnabled reflects localStorage compare_mode ("1" vs other)', () => {
    const env = createMockEnv({ compare_mode: '0' });
    assert.strictEqual(env.ChatCompare.enabled(), false);

    env.localStorage.setItem('compare_mode', '1');
    assert.strictEqual(env.ChatCompare.enabled(), true);

    env.localStorage.setItem('compare_mode', '');
    assert.strictEqual(env.ChatCompare.enabled(), false);

    env.localStorage.removeItem('compare_mode');
    assert.strictEqual(env.ChatCompare.enabled(), false);
  });

  it('AC3.2 - Clicking #btn-compare toggles localStorage and updates button/list classes', () => {
    const env = createMockEnv({ compare_mode: '0' });
    const btn = env.elementsById['btn-compare'];
    const list = env.elementsById['messages-list'];

    assert.strictEqual(btn.classList.contains('active'), false);
    assert.strictEqual(list.classList.contains('compare-on'), false);

    // Click bật
    btn.dispatchEvent('click');
    assert.strictEqual(env.localStorage.getItem('compare_mode'), '1');
    assert.strictEqual(btn.classList.contains('active'), true);
    assert.strictEqual(list.classList.contains('compare-on'), true);

    // Click tắt
    btn.dispatchEvent('click');
    assert.strictEqual(env.localStorage.getItem('compare_mode'), '0');
    assert.strictEqual(btn.classList.contains('active'), false);
    assert.strictEqual(list.classList.contains('compare-on'), false);
  });

  it('AC3.3 - app.js handles disabled compare cleanly without creating compare-row', () => {
    // Contract verification on app.js source:
    assert.match(
      appJsSource,
      /const cmpRow = ChatCompare\.enabled\(\) \? ChatCompare\.createRow\(\) : null;/,
      'cmpRow phải là null khi ChatCompare.enabled() trả về false'
    );
    assert.match(
      appJsSource,
      /if \(cmpRow\) ChatCompare\.askChatbot\(question, currentSessionId, cmpRow\.chatbot\);/,
      'ChatCompare.askChatbot chỉ được gọi khi cmpRow khác null'
    );
  });
});

describe('AC4: Chatbot API request & in-memory session history (max 10)', () => {
  it('AC4.1 - askChatbot sends POST /api/chatbot/chat with message, session_id, and history', async () => {
    const env = createMockEnv();
    const row = env.ChatCompare.createRow();

    env.setFetchHandler(async () =>
      buildSsePayload([{ type: 'TEXT_MESSAGE_CONTENT', delta: 'Trả lời test' }])
    );

    await env.ChatCompare.askChatbot('Hỏi câu 1', 'session-123', row.chatbot);

    assert.strictEqual(env.fetchCalls.length, 1);
    const call = env.fetchCalls[0];
    assert.strictEqual(call.url, '/api/chatbot/chat');
    assert.strictEqual(call.opts.method, 'POST');
    assert.strictEqual(call.opts.headers['Content-Type'], 'application/json');

    const body = JSON.parse(call.opts.body);
    assert.strictEqual(body.message, 'Hỏi câu 1');
    assert.strictEqual(body.session_id, 'session-123');
    assert.deepStrictEqual(body.history, []);
  });

  it('AC4.2 - History accumulates turn by turn for the session', async () => {
    const env = createMockEnv();
    const row1 = env.ChatCompare.createRow();
    const row2 = env.ChatCompare.createRow();

    env.setFetchHandler(async () =>
      buildSsePayload([{ type: 'TEXT_MESSAGE_CONTENT', delta: 'Câu trả lời 1' }])
    );

    await env.ChatCompare.askChatbot('Câu hỏi 1', 'sess-accumulate', row1.chatbot);

    env.setFetchHandler(async () =>
      buildSsePayload([{ type: 'TEXT_MESSAGE_CONTENT', delta: 'Câu trả lời 2' }])
    );

    await env.ChatCompare.askChatbot('Câu hỏi 2', 'sess-accumulate', row2.chatbot);

    assert.strictEqual(env.fetchCalls.length, 2);
    const secondCallBody = JSON.parse(env.fetchCalls[1].opts.body);
    assert.deepStrictEqual(secondCallBody.history, [
      { role: 'user', content: 'Câu hỏi 1' },
      { role: 'assistant', content: 'Câu trả lời 1' },
    ]);
  });

  it('AC4.3 - History retains at most 10 messages across turns', async () => {
    const env = createMockEnv();

    env.setFetchHandler(async (url, opts) => {
      const b = JSON.parse(opts.body);
      return buildSsePayload([{ type: 'TEXT_MESSAGE_CONTENT', delta: `Đáp cho ${b.message}` }]);
    });

    // Gửi 6 câu hỏi (mỗi câu tạo 2 items user + assistant = tổng 12 items nếu không cắt)
    for (let i = 1; i <= 6; i++) {
      const row = env.ChatCompare.createRow();
      await env.ChatCompare.askChatbot(`Q${i}`, 'sess-cap', row.chatbot);
    }

    // Lượt thứ 7: kiểm tra history gửi đi tối đa 10 tin nhắn
    const row7 = env.ChatCompare.createRow();
    await env.ChatCompare.askChatbot('Q7', 'sess-cap', row7.chatbot);

    const call7 = env.fetchCalls[6];
    const body7 = JSON.parse(call7.opts.body);
    assert.ok(body7.history.length <= 10, `History length (${body7.history.length}) phải <= 10`);
    assert.strictEqual(body7.history.length, 10);
    // 2 tin nhắn đầu tiên (Q1 user + assistant) phải bị loại bỏ
    assert.strictEqual(body7.history[0].content, 'Q2');
  });

  it('AC4.4 - Different session_ids maintain isolated histories', async () => {
    const env = createMockEnv();

    env.setFetchHandler(async () =>
      buildSsePayload([{ type: 'TEXT_MESSAGE_CONTENT', delta: 'Đáp' }])
    );

    const rowA = env.ChatCompare.createRow();
    await env.ChatCompare.askChatbot('Câu hỏi A', 'session-A', rowA.chatbot);

    const rowB = env.ChatCompare.createRow();
    await env.ChatCompare.askChatbot('Câu hỏi B', 'session-B', rowB.chatbot);

    const bodyB = JSON.parse(env.fetchCalls[1].opts.body);
    assert.deepStrictEqual(bodyB.history, [], 'session-B không được chứa lịch sử của session-A');
  });

  it('AC4.5 - Failed request does not append to history', async () => {
    const env = createMockEnv();
    const row1 = env.ChatCompare.createRow();

    // Lượt 1: lỗi mạng
    env.setFetchHandler(async () => {
      throw new Error('Connection refused');
    });

    await env.ChatCompare.askChatbot('Câu hỏi lỗi', 'sess-fail', row1.chatbot);

    // Lượt 2: thành công
    const row2 = env.ChatCompare.createRow();
    env.setFetchHandler(async () =>
      buildSsePayload([{ type: 'TEXT_MESSAGE_CONTENT', delta: 'OK' }])
    );

    await env.ChatCompare.askChatbot('Câu hỏi tiếp', 'sess-fail', row2.chatbot);

    const body2 = JSON.parse(env.fetchCalls[1].opts.body);
    assert.deepStrictEqual(body2.history, [], 'Không được lưu tin nhắn khi turn trước failed');
  });
});

describe('AC5: SSE event handling (delta, Chart.js, RUN_ERROR, network error)', () => {
  it('AC5.1 - TEXT_MESSAGE_CONTENT accumulates deltas and renders markdown', async () => {
    const env = createMockEnv();
    const row = env.ChatCompare.createRow();

    let renderedWith = '';
    env.ChatCompare.setRenderer((text) => {
      renderedWith = `MD:${text}`;
      return renderedWith;
    });

    env.setFetchHandler(async () =>
      buildSsePayload([
        { type: 'TEXT_MESSAGE_CONTENT', delta: 'Xin ' },
        { type: 'TEXT_MESSAGE_CONTENT', delta: 'chào ' },
        { type: 'TEXT_MESSAGE_CONTENT', delta: 'Hưng Phú!' },
      ])
    );

    await env.ChatCompare.askChatbot('Chào', 'sess-sse', row.chatbot);

    const bubble = row.chatbot.body.querySelector('.bubble-text');
    assert.ok(bubble, 'Phải tạo bubble-text');
    assert.strictEqual(bubble.innerHTML, 'MD:Xin chào Hưng Phú!');
  });

  it('AC5.2 - CUSTOM event with name: "chart" draws Chart.js when defined', async () => {
    const env = createMockEnv();
    const row = env.ChatCompare.createRow();

    const chartPayload = {
      type: 'bar',
      title: 'Lưu lượng xe KCN',
      labels: ['T2', 'T3', 'T4'],
      series: [{ name: 'Xe vào', data: [12, 19, 3] }],
    };

    env.setFetchHandler(async () =>
      buildSsePayload([
        { type: 'TEXT_MESSAGE_CONTENT', delta: 'Biểu đồ bên dưới:' },
        { type: 'CUSTOM', name: 'chart', value: chartPayload },
      ])
    );

    await env.ChatCompare.askChatbot('Xem biểu đồ', 'sess-chart', row.chatbot);

    assert.strictEqual(env.chartCalls.length, 1, 'Phải khởi tạo 1 instance Chart.js');
    const { config } = env.chartCalls[0];
    assert.strictEqual(config.type, 'bar');
    assert.deepStrictEqual(Array.from(config.data.labels), ['T2', 'T3', 'T4']);
    assert.strictEqual(config.data.datasets[0].label, 'Xe vào');
  });

  it('AC5.3 - CUSTOM event safely guards when Chart is undefined', async () => {
    const env = createMockEnv();
    delete env.context.Chart; // Giả lập Chart.js chưa load
    const row = env.ChatCompare.createRow();

    env.setFetchHandler(async () =>
      buildSsePayload([
        { type: 'CUSTOM', name: 'chart', value: { type: 'bar', labels: [], series: [] } },
      ])
    );

    // Không được throw lỗi
    await assert.doesNotReject(async () => {
      await env.ChatCompare.askChatbot('Chart test', 'sess-guard', row.chatbot);
    });
  });

  it('AC5.4 - RUN_ERROR marks column as failed and renders error warning', async () => {
    const env = createMockEnv();
    const row = env.ChatCompare.createRow();

    env.setFetchHandler(async () =>
      buildSsePayload([
        { type: 'TEXT_MESSAGE_CONTENT', delta: 'Bắt đầu...' },
        { type: 'RUN_ERROR', error: 'Database timeout query' },
      ])
    );

    await env.ChatCompare.askChatbot('Query nặng', 'sess-run-err', row.chatbot);

    const metricsEl = row.chatbot.el.querySelector('.compare-metrics');
    assert.ok(metricsEl?.className.includes('failed'), 'Metrics phải có class failed');
    assert.ok(metricsEl?.textContent.includes('· lỗi'), 'Metrics text phải có đuôi · lỗi');

    const bubble = row.chatbot.body.querySelector('.bubble-text');
    assert.ok(bubble?.innerHTML.includes('⚠️ Database timeout query'));
  });

  it('AC5.5 - Network or HTTP error marks column as failed', async () => {
    const env = createMockEnv();
    const row = env.ChatCompare.createRow();

    env.setFetchHandler(async () => ({
      ok: false,
      status: 502,
      body: { getReader: () => ({ read: async () => ({ done: true }) }) },
    }));

    await env.ChatCompare.askChatbot('Mạng lỗi', 'sess-net-err', row.chatbot);

    const metricsEl = row.chatbot.el.querySelector('.compare-metrics');
    assert.ok(metricsEl?.className.includes('failed'), 'Metrics phải có class failed');

    const bubble = row.chatbot.body.querySelector('.bubble-text');
    assert.ok(bubble?.innerHTML.includes('Lỗi kết nối chatbot: HTTP 502'));
  });
});

describe('AC6: Responsive layout CSS media query (<900px)', () => {
  it('AC6.1 - style.css contains @media (max-width: 900px) with single column .compare-row', () => {
    assert.match(
      styleCssSource,
      /@media\s*\(\s*max-width\s*:\s*900px\s*\)\s*\{[\s\S]*?\.compare-row\s*\{[\s\S]*?grid-template-columns\s*:\s*1fr;?[\s\S]*?\}[\s\S]*?\}/,
      'style.css phải chứa media query max-width 900px chuyển .compare-row thành 1fr'
    );
  });

  it('AC6.2 - style.css defines standard compare-row and compare-col layout classes', () => {
    assert.match(styleCssSource, /\.compare-row\s*\{[^}]*grid-template-columns:\s*1fr\s+1fr/);
    assert.match(styleCssSource, /\.compare-metrics\.done\s*\{/);
    assert.match(styleCssSource, /\.compare-metrics\.failed\s*\{/);
    assert.match(styleCssSource, /\.messages-list\.compare-on\s*\{/);
  });
});

describe('AC7: Syntax validity (node --check)', () => {
  it('AC7.1 - compare.js passes syntax check (node --check)', () => {
    const res = execFileSync(process.execPath, ['--check', COMPARE_JS_PATH], { encoding: 'utf8' });
    assert.strictEqual(res, '', 'node --check frontend/compare.js không được có lỗi cú pháp');
  });

  it('AC7.2 - app.js passes syntax check (node --check)', () => {
    const res = execFileSync(process.execPath, ['--check', APP_JS_PATH], { encoding: 'utf8' });
    assert.strictEqual(res, '', 'node --check frontend/app.js không được có lỗi cú pháp');
  });
});
