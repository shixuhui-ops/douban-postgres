// Run with: node tests/frontend-regression.cjs
// Executes the application in a simulated DOM; does not claim browser coverage.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const elements = new Map();
function element(selector) {
    if (!elements.has(selector)) elements.set(selector, {
        innerHTML: '', textContent: '', value: '', disabled: false, dataset: {}, listeners: {},
        addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); },
        classList: { add() {}, remove() {}, toggle() {} }, scrollIntoView() {},
    });
    return elements.get(selector);
}
element('#recordType').value = 'statuses';
const requests = [];
let gate = null;
let fail = false;
let allowDelete = true;
let feed = [];
const record = { work_id: 1, id: 7, title: '<Movie>', kind: 'movie', score: 4,
    status: 'done', content: '<script>unsafe</script>', updated_at: '2026-12-10T00:00:00Z' };
const records = [record];
const context = vm.createContext({
    localStorage: {
        getItem(key) { return key.endsWith('token') ? 'token' : JSON.stringify({ id: 1, nickname: 'test', username: 'test' }); },
        setItem() {}, removeItem() {},
    },
    document: { querySelector: element }, Headers, URLSearchParams, Date, console,
    confirm: () => allowDelete,
    FormData: class { constructor(form) { this.values = form.values; } get(key) { return this.values[key]; } },
    fetch: async (url, options = {}) => {
        requests.push({ url, method: options.method || 'GET', body: options.body && JSON.parse(options.body) });
        if (gate) await gate;
        if (fail) return { status: 422, ok: false, text: async () => JSON.stringify({ detail: 'validation error' }) };
        let data = [];
        if (url.includes('/me/feed')) data = { items: feed };
        else if (/\/me\/(ratings|reviews|statuses)/.test(url)) {
            const params = new URL(url, 'http://localhost').searchParams;
            const offset = Number(params.get('offset') || 0);
            data = records.slice(offset, offset + Number(params.get('limit') || 20));
        } else if (url.endsWith('/like')) data = { liked: options.method === 'POST', like_count: options.method === 'POST' ? 1 : 0 };
        return { status: options.method === 'DELETE' && !url.endsWith('/like') ? 204 : 200, ok: true, text: async () => JSON.stringify(data) };
    },
});
vm.runInContext(fs.readFileSync(path.join(root, 'backend/app/static/app.js'), 'utf8').replace(/initialize\(\);\s*$/, ''), context);

async function submit(type, values) {
    const button = { disabled: false };
    const form = { dataset: { recordType: type, workId: '1', reviewId: '7' }, values, querySelector: () => button };
    await element('#recordResults').listeners.submit[0]({ target: { closest: () => form }, preventDefault() {} });
    return button;
}

(async () => {
    const html = fs.readFileSync(path.join(root, 'backend/app/static/index.html'), 'utf8');
    const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
    assert.equal(new Set(ids).size, ids.length);
    assert.ok(ids.includes('recordResults'));

    for (let i = 0; i < 5; i++) context.renderDetail({ id: 1, title: 'Movie', kind: 'movie', tags: [], credits: [], reviews: [] });
    const handlers = element('#detailContent').listeners.click;
    assert.equal(handlers.length, 1);
    const count = { textContent: '' };
    const button = { disabled: false, dataset: { reviewId: '3', liked: 'false' }, parentElement: { querySelector: () => count } };
    const event = { target: { closest: () => button } };
    let release;
    gate = new Promise(resolve => { release = resolve; });
    const first = handlers[0](event);
    await handlers[0](event);
    assert.equal(requests.length, 1);
    release();
    await first;
    gate = null;
    assert.equal(button.dataset.liked, 'true');
    await handlers[0](event);
    assert.equal(requests[1].method, 'DELETE');
    assert.equal(button.dataset.liked, 'false');
    assert.equal(count.textContent, '点赞 0');

    feed = [
        { ...record, nickname: 'Alice', title: 'Movie', activity_type: 'rating', content: null, created_at: record.updated_at },
        { ...record, nickname: 'Bob', title: 'Book', activity_type: 'review', like_count: 2, created_at: record.updated_at },
    ];
    await context.loadFeed();
    const cards = element('#feedResults').innerHTML.match(/<article[\s\S]*?<\/article>/g);
    assert.ok(cards[0].includes('评分 4 / 5 星') && !cards[0].includes('点赞') && !cards[0].includes('null'));
    assert.ok(cards[1].includes('短评了') && cards[1].includes('点赞 2') && cards[1].includes('&lt;script&gt;'));

    vm.runInContext('state.currentWorkId = null', context);
    for (const type of ['statuses', 'ratings', 'reviews']) {
        element('#recordType').value = type;
        await context.loadRecords();
        const content = element('#recordResults').innerHTML;
        assert.ok(content.includes('&lt;Movie&gt;') && content.includes('record-form'));
        if (type === 'reviews') assert.ok(content.includes('&lt;script&gt;unsafe&lt;/script&gt;'));
        if (type === 'ratings') assert.ok(content.includes('value="4" selected'));
        if (type === 'statuses') assert.ok(content.includes('value="done" selected'));
    }
    records.push(...Array.from({ length: 9 }, (_, i) => ({ ...record, work_id: i + 2 })));
    await context.loadRecords();
    assert.equal(element('#nextRecordPage').disabled, false);
    await element('#nextRecordPage').listeners.click[0]();
    assert.ok(requests.at(-1).url.endsWith('offset=8'));
    assert.equal(element('#previousRecordPage').disabled, false);
    await element('#previousRecordPage').listeners.click[0]();
    assert.ok(requests.at(-1).url.endsWith('offset=0'));

    for (const [type, values, method, suffix] of [
        ['ratings', { score: '5' }, 'PUT', '/works/1/rating'],
        ['reviews', { content: 'edited' }, 'PATCH', '/reviews/7'],
        ['statuses', { status: 'wish' }, 'PUT', '/works/1/status'],
    ]) {
        const start = requests.length;
        await submit(type, values);
        assert.equal(requests[start].method, method);
        assert.ok(requests[start].url.endsWith(suffix));
        assert.deepEqual(requests[start].body, type === 'ratings' ? { score: 5 } : values);
        const remove = { disabled: false, dataset: { recordType: type, workId: '1', reviewId: '7' } };
        const click = { target: { closest: selector => selector === '.delete-record' ? remove : null } };
        const beforeDelete = requests.length;
        allowDelete = false;
        await element('#recordResults').listeners.click[0](click);
        assert.equal(requests.length, beforeDelete);
        allowDelete = true;
        await element('#recordResults').listeners.click[0](click);
        assert.equal(requests[beforeDelete].method, 'DELETE');
        assert.ok(requests[beforeDelete].url.endsWith(suffix));
    }
    fail = true;
    assert.equal((await submit('reviews', { content: '' })).disabled, false);
    assert.equal(element('#notice').textContent, 'validation error');
    fail = false;

    gate = new Promise(resolve => { release = resolve; });
    const pending = context.loadRecords();
    await element('#logoutButton').listeners.click[0]();
    release();
    await pending;
    gate = null;
    assert.ok(element('#recordResults').innerHTML.includes('登录后'));
    assert.ok(!element('#recordResults').innerHTML.includes('&lt;Movie&gt;'));
    assert.equal(element('#recordType').disabled, true);
    console.log('PASS: unique IDs; single like listener; rapid click/unlike; feed types; record rendering/pagination; editing/deletion; retry; logout with pending response');
})().catch(error => { console.error(error); process.exitCode = 1; });
