// Run via scripts/run_browser_acceptance.py, which owns the temporary database.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.argv[3] || 'playwright-core');
const base = process.argv[2];
const output = path.join(__dirname, 'artifacts');

async function main() {
    const browser = await chromium.launch({ headless: true });
    let page;
    try {
        const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
        page = await context.newPage();
        page.setDefaultTimeout(15000);
        const errors = [];
        page.on('pageerror', error => errors.push(error.message));
        page.on('dialog', dialog => dialog.accept());
        const request = context.request;
        async function api(url, method = 'GET', data, token) {
            const response = await request.fetch(base + '/api/v1' + url, {
                method, ...(data === undefined ? {} : { data }),
                headers: token ? { Authorization: `Bearer ${token}` } : {},
            });
            assert.ok(response.ok(), `${method} ${url}: ${response.status()}`);
            return response.status() === 204 ? null : response.json();
        }
        const password = 'BrowserAcceptancePassword!';
        const owner = await api('/auth/register', 'POST', { username: 'browser_owner', nickname: 'Browser Owner', password });
        const other = await api('/auth/register', 'POST', { username: 'browser_other', nickname: 'Browser Other', password });
        const movies = await api('/works');
        const work = movies[0].id;
        const review = await api(`/works/${work}/reviews`, 'POST', { content: 'Other user review' }, other.access_token);
        const publicList = await api('/lists', 'POST', { name: 'Other public list', description: 'Public introduction' }, other.access_token);
        await api(`/lists/${publicList.id}/items`, 'POST', { work_id: work, recommendation: 'Public recommendation' }, other.access_token);
        await api(`/users/${owner.user.id}/follow`, 'POST', undefined, other.access_token);
        await api(`/works/${work}/rating`, 'PUT', { score: 4 }, other.access_token);
        await page.goto(base);
        await page.locator('#workResults .work-card').first().waitFor();
        assert.match(await page.locator('#workResults').innerText(), /社区 暂无评分 \/ 5|社区 ★ 4\.0 \/ 5/);
        assert.match(await page.locator('#workResults').innerText(), /豆瓣 9\.7 \/ 10/);
        async function login(username) {
            await page.locator('#username').fill(username);
            await page.locator('#password').fill(password);
            await page.locator('#authForm button[type=submit]').click();
            await page.waitForFunction(() => document.querySelector('#userSummary').textContent.includes('已登录'));
            await page.waitForFunction(() => !document.querySelector('#listResults').textContent.includes('登录后'));
        }
        async function openMovie() {
            await page.locator(`#workResults .open-work[data-work-id="${work}"]`).click();
            await page.locator('#detailContent .like-button').waitFor();
        }
        await login('browser_owner');
        await openMovie();
        assert.match(await page.locator('#detailContent').innerText(), /4 星：1 人/);
        await page.locator('#detailContent .like-button').click();
        await page.waitForFunction(() => document.querySelector('.like-button').dataset.liked === 'true');
        await page.reload();
        await page.waitForFunction(() => document.querySelector('#userSummary').textContent.includes('已登录'));
        await page.locator('#workResults .work-card').first().waitFor();
        await openMovie();
        assert.equal(await page.locator('.like-button').innerText(), '取消点赞');
        const cancellation = page.waitForRequest(req => req.url().endsWith(`/reviews/${review.id}/like`) && req.method() === 'DELETE');
        await page.locator('.like-button').click();
        await cancellation;
        await page.waitForFunction(() => document.querySelector('.like-button').dataset.liked === 'false');
        assert.match(await page.locator('.review-card').innerText(), /点赞 0/);
        console.log('PASS: scores and reload/unlike');

        await page.locator('#listName').fill('My browser list');
        await page.locator('#listDescription').fill('Original description');
        await page.locator('#createListForm button').click();
        await page.locator('#listResults .list-edit-form').waitFor();
        await page.waitForFunction(() => document.querySelector('#addToListForm select')?.options.length === 2);
        const listId = await page.locator('#listResults .list-edit-form').getAttribute('data-list-id');
        for (const [index, movie] of movies.entries()) {
            await page.locator(`#workResults .open-work[data-work-id="${movie.id}"]`).click();
            await page.waitForFunction(title => document.querySelector('#detailContent .detail-title')?.textContent === title, movie.title);
            await page.waitForFunction(id => document.querySelector('#addToListForm select')?.querySelector(`option[value="${id}"]`), listId);
            await page.locator('#addToListForm select').selectOption(listId);
            await page.locator('#addToListForm input').fill('Original recommendation');
            const added = page.waitForResponse(res => res.url().endsWith(`/lists/${listId}/items`) && res.request().method() === 'POST');
            await page.locator('#addToListForm button').click();
            assert.equal((await added).status(), 201);
            await page.waitForFunction(count => document.querySelectorAll('#listResults .list-item-form').length === count, index + 1);
            await page.locator('#detailContent .detail-title').waitFor();
        }
        await page.waitForFunction(() => document.querySelectorAll('#listResults .list-item-form').length === 2);
        const edit = page.locator('#listResults .list-edit-form');
        await edit.locator('input[name=name]').fill('Renamed browser list');
        await edit.locator('textarea').fill('Updated description');
        await edit.locator('button').click();
        await page.waitForFunction(() => document.querySelector('#listResults h3').textContent === 'Renamed browser list');
        const item = page.locator('#listResults .list-item-form').first();
        await item.locator('textarea').fill('Updated recommendation');
        await item.locator('input').fill('3');
        const saved = page.waitForResponse(res => res.url().includes(`/lists/${listId}/items/`) && res.request().method() === 'PATCH');
        await item.locator('button').click();
        assert.equal((await saved).status(), 200);
        await page.waitForFunction(() => [...document.querySelectorAll('#listResults textarea[name=recommendation]')].some(node => node.value === 'Updated recommendation'));

        await page.locator('#publicUserId').fill(String(other.user.id));
        await page.locator('#publicListsForm button').click();
        await page.locator('#publicListResults .open-work').waitFor();
        assert.match(await page.locator('#publicListResults').innerText(), /Public recommendation/);
        assert.equal(await page.locator('#publicListResults .delete-list').count(), 0);
        await page.locator('#refreshFollowers').click();
        await page.waitForFunction(() => document.querySelector('#followersResults').textContent.includes('Browser Other'));
        await page.locator('#followUserId').fill(String(other.user.id));
        await page.locator('#followForm button').click();
        await page.locator('.unfollow-button').waitFor();
        await page.waitForFunction(() => document.querySelector('#feedResults').textContent.includes('评分了') && document.querySelector('#feedResults').textContent.includes('短评了'));
        fs.mkdirSync(output, { recursive: true });
        await page.screenshot({ path: path.join(output, 'community-desktop.png'), fullPage: true });
        await page.setViewportSize({ width: 390, height: 844 });
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1));
        await page.screenshot({ path: path.join(output, 'community-mobile.png'), fullPage: true });
        await page.setViewportSize({ width: 1440, height: 1000 });

        const removed = page.waitForResponse(res => res.url().includes(`/lists/${listId}/items/`) && res.request().method() === 'DELETE');
        await page.locator('#listResults .remove-list-item').first().click();
        assert.equal((await removed).status(), 204);
        await page.waitForFunction(() => document.querySelectorAll('#listResults .list-item-form').length === 1);
        const deleted = page.waitForResponse(res => res.url().endsWith(`/lists/${listId}`) && res.request().method() === 'DELETE');
        await page.locator('#listResults .delete-list').click();
        assert.equal((await deleted).status(), 204);
        await page.waitForFunction(() => document.querySelectorAll('#listResults .list-edit-form').length === 0);
        await api('/lists', 'POST', { name: 'Old session private list' }, owner.access_token);

        // Fetch real server responses, hold them until after logout/account switch.
        const ownerBrowserToken = await page.evaluate(() => state.token);
        let release;
        const gate = new Promise(resolve => { release = resolve; });
        let resolveArrived;
        const arrived = new Promise(resolve => { resolveArrived = resolve; });
        let held = 0;
        await page.route('**/api/v1/**', async route => {
            const url = new URL(route.request().url());
            const privateRead = ['/api/v1/me/lists', '/api/v1/me/following', '/api/v1/me/feed', '/api/v1/me/statuses', `/api/v1/users/${owner.user.id}/followers`, `/api/v1/works/${work}`].includes(url.pathname);
            const listWrite = url.pathname === '/api/v1/lists' && route.request().method() === 'POST';
            if ((privateRead || listWrite) && route.request().headers().authorization === `Bearer ${ownerBrowserToken}`) {
                const response = await route.fetch();
                held += 1;
                if (held === 7) resolveArrived();
                await gate;
                await route.fulfill({ response });
            } else await route.continue();
        });
        const pending = page.evaluate(id => Promise.all([loadLists(), loadFollowing(), loadFeed(), loadFollowers(), loadRecords(), openWork(id)]), work);
        await page.locator('#listName').fill('Pending old session list');
        await page.locator('#createListForm button').click();
        let arrivalTimeout;
        try {
            await Promise.race([arrived, new Promise((_, reject) => {
                arrivalTimeout = setTimeout(() => reject(new Error(`Only ${held}/7 delayed responses arrived`)), 15000);
            })]);
        } finally { clearTimeout(arrivalTimeout); }
        await page.locator('#logoutButton').click();
        assert.match(await page.locator('#listResults').innerText(), /登录后/);
        await login('browser_other');
        release();
        await pending;
        assert.ok(!(await page.locator('#listResults').innerText()).includes('Old session private list'));
        assert.ok(!(await page.locator('#followingResults').innerText()).includes('Browser Other'));
        assert.ok(!(await page.locator('#feedResults').innerText()).includes('Other user review'));
        assert.ok(!(await page.locator('#followersResults').innerText()).includes('Browser Other'));
        assert.ok(await page.evaluate(() => state.lists.every(list => list.name !== 'Old session private list')));
        assert.ok(await page.locator('#workDetail').evaluate(node => node.classList.contains('hidden')));
        assert.equal(await page.locator('#listName').inputValue(), 'Pending old session list');
        assert.ok(!(await page.locator('#notice').innerText()).includes('书单已创建'));
        await page.unroute('**/api/v1/**');
        assert.deepEqual(errors, []);
        console.log('PASS: real Chromium desktop/mobile; distinct score scales; star counts; like/reload/unlike; two-work list CRUD; public lists; followers/feed; seven delayed read/write responses after logout/account switch; no page errors.');
    } catch (error) {
        if (page && !page.isClosed()) {
            fs.mkdirSync(output, { recursive: true });
            await page.screenshot({ path: path.join(output, 'browser-failure.png'), fullPage: true });
            console.error('Page notice:', await page.locator('#notice').innerText());
        }
        throw error;
    } finally {
        await browser.close();
    }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
