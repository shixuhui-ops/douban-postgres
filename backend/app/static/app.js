"use strict";

const API = "/api/v1";
const PAGE_SIZE = 8;
const STORAGE_TOKEN = "shiguang_access_token";
const STORAGE_USER = "shiguang_user";

const state = {
    token: localStorage.getItem(STORAGE_TOKEN),
    user: JSON.parse(localStorage.getItem(STORAGE_USER) || "null"),
    offset: 0,
    rankingMode: false,
    totalOnPage: 0,
    currentWorkId: null,
    lists: [],
    recordsOffset: 0,
    recordsCount: 0,
    recordsRequest: 0,
};

const $ = (selector, root = document) => root.querySelector(selector);

function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
    })[character]);
}

function showNotice(message, isError = false) {
    const notice = $("#notice");
    notice.textContent = message;
    notice.classList.toggle("error", isError);
}

async function api(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (state.token) {
        headers.set("Authorization", `Bearer ${state.token}`);
    }
    if (options.body !== undefined) {
        headers.set("Content-Type", "application/json");
    }

    const response = await fetch(`${API}${path}`, {
        ...options,
        headers,
    });

    if (response.status === 204) {
        return null;
    }

    const text = await response.text();
    let data = null;
    if (text) {
        try {
            data = JSON.parse(text);
        } catch {
            data = text;
        }
    }

    if (!response.ok) {
        const detail = data && typeof data === "object"
            ? data.detail
            : null;
        let message = "";

        if (Array.isArray(detail)) {
            message = detail.map((item) => {
                if (item && typeof item === "object") {
                    const location = Array.isArray(item.loc)
                        ? `${item.loc.join(".")}: `
                        : "";
                    return `${location}${item.msg || JSON.stringify(item)}`;
                }
                return String(item);
            }).join("；");
        } else if (typeof detail === "string") {
            message = detail;
        } else if (detail !== null && detail !== undefined) {
            message = JSON.stringify(detail);
        }

        throw new Error(message || `请求失败（HTTP ${response.status}）`);
    }
    return data;
}

function requireLogin() {
    if (state.token) {
        return true;
    }
    showNotice("请先登录后再使用此功能。", true);
    $("#authForm").scrollIntoView({ behavior: "smooth", block: "center" });
    return false;
}

function updateAuthView() {
    const loggedIn = Boolean(state.token && state.user);
    $("#userSummary").textContent = loggedIn
        ? `已登录：${state.user.nickname}（${state.user.username}）`
        : "登录后即可评分、评论和管理书单。";
    $("#logoutButton").classList.toggle("hidden", !loggedIn);
    $("#authMode").disabled = loggedIn;
    $("#username").disabled = loggedIn;
    $("#password").disabled = loggedIn;
    $("#nicknameField").classList.toggle(
        "hidden",
        loggedIn || $("#authMode").value !== "register",
    );
    $("#authForm button[type='submit']").classList.toggle("hidden", loggedIn);
    $("#recordType").disabled = !loggedIn;
    $("#refreshRecords").disabled = !loggedIn;

    if (!loggedIn) {
        state.recordsRequest += 1;
        state.recordsOffset = 0;
        state.recordsCount = 0;
        $("#recordResults").innerHTML =
            '<p class="muted">登录后查看自己的状态、评分和短评。</p>';
        $("#previousRecordPage").disabled = true;
        $("#nextRecordPage").disabled = true;
        $("#recordPageLabel").textContent = "第 1 页";
        $("#listResults").innerHTML =
            '<p class="muted">登录后查看和创建自己的书单。</p>';
        $("#followingResults").innerHTML =
            '<p class="muted">登录后查看关注的人。</p>';
        $("#feedResults").innerHTML =
            '<p class="muted">登录后查看关注动态。</p>';
    }
}

function kindLabel(kind) {
    return kind === "book" ? "图书" : "电影";
}

function formatScore(value) {
    return value === null || value === undefined
        ? "暂无评分"
        : `★ ${Number(value).toFixed(1)}`;
}

async function checkHealth() {
    const dot = $("#healthIndicator");
    try {
        await fetch("/health");
        dot.classList.add("online");
        dot.classList.remove("offline");
        $("#healthText").textContent = "服务连接正常";
    } catch {
        dot.classList.add("offline");
        dot.classList.remove("online");
        $("#healthText").textContent = "服务暂不可用";
    }
}

async function loadWorks() {
    const params = new URLSearchParams({
        limit: String(PAGE_SIZE),
        offset: String(state.offset),
    });
    const query = $("#searchQuery").value.trim();
    const tag = $("#searchTag").value.trim();
    const kind = $("#searchKind").value;

    if (query) params.set("q", query);
    if (tag) params.set("tag", tag);
    if (kind) params.set("kind", kind);

    const container = $("#workResults");
    container.innerHTML = '<p class="muted">正在加载作品…</p>';

    try {
         const works = state.rankingMode
            ? await api(`/works/rankings/top-rated?limit=${PAGE_SIZE}&min_ratings=1`)
            : await api(`/works?${params.toString()}`);
        state.totalOnPage = works.length;
        $("#resultCount").textContent =
            works.length ? `本页 ${works.length} 部` : "没有找到作品";
        $("#pageLabel").textContent =
            `第 ${Math.floor(state.offset / PAGE_SIZE) + 1} 页`;
        $("#previousPage").disabled =
            state.rankingMode || state.offset === 0;
        $("#nextPage").disabled =
            state.rankingMode || works.length < PAGE_SIZE;
        if (!works.length) {
            container.innerHTML =
                '<p class="muted">没有找到符合条件的作品，试试调整搜索条件。</p>';
            return;
        }

        container.innerHTML = works.map((work) => `
            <article class="work-card">
                <div class="work-card-top">
                    <div>
                        <h3>${escapeHtml(work.title)}</h3>
                        ${work.original_title
                            ? `<p class="muted">${escapeHtml(work.original_title)}</p>`
                            : ""}
                    </div>
                    <span class="pill">${kindLabel(work.kind)}</span>
                </div>
                <div class="work-meta">
                    ${work.release_year
                        ? `<span class="pill">${escapeHtml(work.release_year)}</span>`
                        : ""}
                    <span class="work-rating">${formatScore(
                        work.average_score ?? work.source_rating,
                    )}</span>
                </div>
                <div class="tag-list">
                    ${(work.tags || []).map((tagName) =>
                        `<span class="tag">${escapeHtml(tagName)}</span>`
                    ).join("")}
                </div>
                <button class="button button-secondary open-work"
                        type="button" data-work-id="${Number(work.id)}">
                    查看详情
                </button>
            </article>
        `).join("");
    } catch (error) {
        container.innerHTML = "";
        showNotice(error.message, true);
    }
}

function renderDetail(work) {
    const detail = $("#workDetail");
    const container = $("#detailContent");
    state.currentWorkId = work.id;

    const tags = (work.tags || []).map((tagName) =>
        `<span class="tag">${escapeHtml(tagName)}</span>`
    ).join("");

    const credits = (work.credits || []).length
        ? work.credits.map((credit) =>
            `<p>${escapeHtml(credit.role)}：${escapeHtml(credit.person_name)}</p>`
        ).join("")
        : '<p class="muted">暂无演职人员信息。</p>';

    const reviews = (work.reviews || []).length
        ? work.reviews.map((review) => `
            <article class="review-card">
                <div class="review-byline">
                    ${escapeHtml(review.author_name || "匿名用户")}
                    · ${review.is_source ? "来源评论" : "用户评论"}
                    · ${escapeHtml(new Date(review.created_at).toLocaleDateString())}
                    ${review.user_score
                        ? `· 评分 ${escapeHtml(review.user_score)}`
                        : ""}
                </div>
                <p>${escapeHtml(review.content)}</p>
                <div class="detail-actions">
                    <span class="muted">点赞 ${Number(review.likes_count || 0)}</span>
                    <button class="button button-quiet like-button"
                            type="button"
                            data-review-id="${Number(review.id)}"
                            data-liked="false">
                        点赞
                    </button>
                </div>
            </article>
        `).join("")
        : '<p class="muted">还没有评论。</p>';

    const listOptions = state.lists.map((list) =>
        `<option value="${Number(list.id)}">${escapeHtml(list.name)}</option>`
    ).join("");

    container.innerHTML = `
        <h2 class="detail-title">${escapeHtml(work.title)}</h2>
        ${work.original_title
            ? `<p class="muted">${escapeHtml(work.original_title)}</p>`
            : ""}
        <div class="work-meta">
            <span class="pill">${kindLabel(work.kind)}</span>
            ${work.release_year
                ? `<span class="pill">${escapeHtml(work.release_year)}</span>`
                : ""}
            <span class="work-rating">
                社区 ${formatScore(work.average_score)} · ${Number(work.rating_count || 0)} 人评分
            </span>
            ${work.source_rating
                ? `<span class="muted">豆瓣 ${escapeHtml(work.source_rating)}（${Number(work.source_rating_count || 0)}）</span>`
                : ""}
        </div>
        <div class="tag-list">${tags || '<span class="muted">暂无标签</span>'}</div>
        ${work.summary
            ? `<p>${escapeHtml(work.summary)}</p>`
            : ""}
        ${work.douban_url
            ? `<p><a href="${escapeHtml(work.douban_url)}"
                    target="_blank" rel="noreferrer">查看来源页面</a></p>`
            : ""}

        <section class="detail-section">
            <h3>演职人员</h3>
            ${credits}
        </section>

        <section class="detail-section">
            <h3>记录与评分</h3>
            <div class="detail-actions">
                <form id="ratingForm" class="inline-form">
                    <label>
                        <span>我的评分</span>
                        <select name="score" required>
                            <option value="">选择 1–5 星</option>
                            <option value="5">5 星 · 很喜欢</option>
                            <option value="4">4 星 · 喜欢</option>
                            <option value="3">3 星 · 一般</option>
                            <option value="2">2 星 · 不太喜欢</option>
                            <option value="1">1 星 · 不喜欢</option>
                        </select>
                    </label>
                    <button class="button button-primary" type="submit">提交评分</button>
                </form>
                <form id="statusForm" class="inline-form">
                    <label>
                        <span>观看 / 阅读状态</span>
                        <select name="status" required>
                            <option value="wish">想看 / 想读</option>
                            <option value="in_progress">正在看 / 正在读</option>
                            <option value="done">已看 / 已读</option>
                            <option value="dropped">暂时搁置</option>
                        </select>
                    </label>
                    <button class="button button-secondary" type="submit">保存状态</button>
                </form>
            </div>
            <form id="addToListForm" class="inline-form">
                <label>
                    <span>加入我的书单</span>
                    <select name="list_id" ${state.lists.length ? "required" : "disabled"}>
                        <option value="">${state.lists.length ? "选择书单" : "请先创建书单"}</option>
                        ${listOptions}
                    </select>
                </label>
                <label>
                    <span>推荐语</span>
                    <input name="recommendation" maxlength="500"
                           placeholder="写下推荐这部作品的理由">
                </label>
                <button class="button button-secondary" type="submit"
                        ${state.lists.length ? "" : "disabled"}>
                    加入书单
                </button>
            </form>
        </section>

        <section class="detail-section">
            <h3>写一条评论</h3>
            <form id="reviewForm" class="stack-form">
                <label>
                    <span>评论内容</span>
                    <textarea name="content" rows="4" maxlength="1000"
                              required placeholder="分享你的观后感或阅读感受"></textarea>
                </label>
                <button class="button button-primary" type="submit">发布评论</button>
            </form>
        </section>

        <section class="detail-section">
            <h3>评论（${(work.reviews || []).length}）</h3>
            ${reviews}
        </section>
    `;

    detail.classList.remove("hidden");
    detail.scrollIntoView({ behavior: "smooth", block: "start" });
    bindDetailForms(work.id);
}

async function openWork(workId) {
    try {
        const work = await api(`/works/${workId}`);
        renderDetail(work);
    } catch (error) {
        showNotice(error.message, true);
    }
}

function bindDetailForms(workId) {
    $("#ratingForm").addEventListener("submit", async (event) => {
        event.preventDefault();
        if (!requireLogin()) return;
        const score = Number(new FormData(event.currentTarget).get("score"));
        try {
            await api(`/works/${workId}/rating`, {
                method: "PUT",
                body: JSON.stringify({ score }),
            });
            showNotice("评分已保存。");
            await openWork(workId);
            await loadWorks();
            await loadRecords();
        } catch (error) {
            showNotice(error.message, true);
        }
    });

    $("#statusForm").addEventListener("submit", async (event) => {
        event.preventDefault();
        if (!requireLogin()) return;
        const status = new FormData(event.currentTarget).get("status");
        try {
            await api(`/works/${workId}/status`, {
                method: "PUT",
                body: JSON.stringify({ status }),
            });
            showNotice("观看 / 阅读状态已保存。");
            await loadRecords();
        } catch (error) {
            showNotice(error.message, true);
        }
    });

    $("#reviewForm").addEventListener("submit", async (event) => {
        event.preventDefault();
        if (!requireLogin()) return;
        const content = new FormData(event.currentTarget).get("content");
        try {
            await api(`/works/${workId}/reviews`, {
                method: "POST",
                body: JSON.stringify({ content }),
            });
            showNotice("评论已发布。");
            await openWork(workId);
            await loadRecords();
        } catch (error) {
            showNotice(error.message, true);
        }
    });

    $("#addToListForm").addEventListener("submit", async (event) => {
        event.preventDefault();
        if (!requireLogin()) return;
        const formData = new FormData(event.currentTarget);
        const listId = formData.get("list_id");
        const recommendation = formData.get("recommendation") || null;
        if (!listId) {
            showNotice("请先创建并选择一个书单。", true);
            return;
        }
        try {
            await api(`/lists/${Number(listId)}/items`, {
                method: "POST",
                body: JSON.stringify({
                    work_id: workId,
                    recommendation,
                    position: 0,
                }),
            });
            showNotice("作品已加入书单。");
            await loadLists();
            await openWork(workId);
        } catch (error) {
            showNotice(error.message, true);
        }
    });
}

$("#detailContent").addEventListener("click", async (event) => {
    const button = event.target.closest(".like-button");
    if (!button || button.disabled) return;
    if (!requireLogin()) return;

    const reviewId = Number(button.dataset.reviewId);
    const wasLiked = button.dataset.liked === "true";
    button.disabled = true;
    try {
        const result = await api(`/reviews/${reviewId}/like`, {
            method: wasLiked ? "DELETE" : "POST",
        });
        button.dataset.liked = String(result.liked);
        button.textContent = result.liked ? "取消点赞" : "点赞";
        const count = button.parentElement.querySelector(".muted");
        count.textContent = `点赞 ${result.like_count}`;
    } catch (error) {
        showNotice(error.message, true);
    } finally {
        button.disabled = false;
    }
});

async function loadRecords() {
    if (!state.token) return;
    const token = state.token;
    const requestId = ++state.recordsRequest;
    const type = $("#recordType").value;
    const container = $("#recordResults");
    container.innerHTML = '<p class="muted">正在加载个人记录…</p>';
    $("#previousRecordPage").disabled = true;
    $("#nextRecordPage").disabled = true;
    try {
        const records = await api(`/me/${type}?limit=${PAGE_SIZE}&offset=${state.recordsOffset}`);
        if (token !== state.token || requestId !== state.recordsRequest) return;
        if (!records.length && state.recordsOffset > 0) {
            state.recordsOffset = Math.max(0, state.recordsOffset - PAGE_SIZE);
            await loadRecords();
            return;
        }
        state.recordsCount = records.length;
        $("#recordPageLabel").textContent = `第 ${Math.floor(state.recordsOffset / PAGE_SIZE) + 1} 页`;
        $("#previousRecordPage").disabled = state.recordsOffset === 0;
        $("#nextRecordPage").disabled = records.length < PAGE_SIZE;
        const statusLabels = {
            wish: "想看 / 想读", in_progress: "正在看 / 正在读",
            done: "已看 / 已读", dropped: "暂时搁置",
        };
        container.innerHTML = records.length ? records.map((record) => {
            const editor = type === "reviews"
                ? `<label><span>短评内容</span><textarea name="content" maxlength="1000" required>${escapeHtml(record.content)}</textarea></label>`
                : type === "ratings"
                    ? `<label><span>我的评分</span><select name="score">${[1, 2, 3, 4, 5].map((score) =>
                        `<option value="${score}" ${record.score === score ? "selected" : ""}>${score} 星</option>`
                    ).join("")}</select></label>`
                    : `<label><span>观看 / 阅读状态</span><select name="status">${Object.entries(statusLabels).map(([status, label]) =>
                        `<option value="${status}" ${record.status === status ? "selected" : ""}>${label}</option>`
                    ).join("")}</select></label>`;
            return `
                <article class="list-card">
                    <h3>${escapeHtml(record.title)} · ${kindLabel(record.kind)}</h3>
                    <p>更新于 ${escapeHtml(new Date(record.updated_at).toLocaleString())}</p>
                    <form class="record-form stack-form" data-record-type="${type}"
                          data-work-id="${Number(record.work_id)}" data-review-id="${Number(record.id || 0)}">
                        ${editor}
                        <button class="button button-secondary" type="submit">保存修改</button>
                    </form>
                    <div class="detail-actions">
                        <button class="button button-quiet open-work" type="button" data-work-id="${Number(record.work_id)}">查看作品</button>
                        <button class="button button-quiet delete-record" type="button" data-record-type="${type}"
                                data-work-id="${Number(record.work_id)}" data-review-id="${Number(record.id || 0)}">
                            ${type === "statuses" ? "取消标记" : type === "ratings" ? "删除评分" : "删除短评"}
                        </button>
                    </div>
                </article>
            `;
        }).join("") : '<p class="muted">暂无这类个人记录。</p>';
    } catch (error) {
        if (token !== state.token || requestId !== state.recordsRequest) return;
        container.innerHTML = '<p class="muted">加载失败，请点击“刷新记录”重试。</p>';
        showNotice(error.message, true);
    }
}

function recordPath(type, workId, reviewId) {
    return type === "reviews" ? `/reviews/${reviewId}`
        : `/works/${workId}/${type === "ratings" ? "rating" : "status"}`;
}

async function refreshRecordViews(workId) {
    await Promise.all([loadRecords(), loadWorks()]);
    if (state.currentWorkId === workId) await openWork(workId);
}

$("#recordResults").addEventListener("submit", async (event) => {
    const form = event.target.closest(".record-form");
    if (!form) return;
    event.preventDefault();
    if (!requireLogin()) return;
    const button = $("button[type='submit']", form);
    if (button.disabled) return;
    const type = form.dataset.recordType;
    const workId = Number(form.dataset.workId);
    const values = new FormData(form);
    const body = type === "reviews" ? { content: values.get("content") }
        : type === "ratings" ? { score: Number(values.get("score")) }
            : { status: values.get("status") };
    button.disabled = true;
    try {
        await api(recordPath(type, workId, Number(form.dataset.reviewId)), {
            method: type === "reviews" ? "PATCH" : "PUT",
            body: JSON.stringify(body),
        });
        showNotice("个人记录已更新。");
        await refreshRecordViews(workId);
    } catch (error) {
        showNotice(error.message, true);
    } finally {
        button.disabled = false;
    }
});

$("#recordResults").addEventListener("click", async (event) => {
    const openButton = event.target.closest(".open-work");
    if (openButton) {
        await openWork(Number(openButton.dataset.workId));
        return;
    }
    const button = event.target.closest(".delete-record");
    if (!button || button.disabled || !requireLogin()) return;
    if (!confirm("确定删除这条个人记录吗？")) return;
    const workId = Number(button.dataset.workId);
    button.disabled = true;
    try {
        await api(recordPath(button.dataset.recordType, workId, Number(button.dataset.reviewId)), { method: "DELETE" });
        showNotice("个人记录已删除。");
        await refreshRecordViews(workId);
    } catch (error) {
        showNotice(error.message, true);
    } finally {
        button.disabled = false;
    }
});

$("#recordType").addEventListener("change", async () => {
    state.recordsOffset = 0;
    await loadRecords();
});
$("#refreshRecords").addEventListener("click", () => loadRecords());
$("#previousRecordPage").addEventListener("click", async () => {
    state.recordsOffset = Math.max(0, state.recordsOffset - PAGE_SIZE);
    await loadRecords();
});
$("#nextRecordPage").addEventListener("click", async () => {
    if (state.recordsCount < PAGE_SIZE) return;
    state.recordsOffset += PAGE_SIZE;
    await loadRecords();
});

async function loadLists() {
    if (!state.token) return;
    try {
        state.lists = await api("/me/lists");
        const container = $("#listResults");
        if (!state.lists.length) {
            container.innerHTML = '<p class="muted">还没有书单，创建一份开始收藏吧。</p>';
        } else {
            container.innerHTML = state.lists.map((list) => `
                <article class="list-card">
                    <h3>${escapeHtml(list.name)}</h3>
                    <p>${escapeHtml(list.description || "暂无描述")}</p>
                    <p>${list.items.length} 部作品</p>
                    ${list.items.map((item) => `
                        <p>· ${escapeHtml(item.title)}
                           ${item.recommendation
                               ? `— ${escapeHtml(item.recommendation)}`
                               : ""}
                        </p>
                    `).join("")}
                </article>
            `).join("");
        }

        if (state.currentWorkId) {
            await openWork(state.currentWorkId);
        }
    } catch (error) {
        showNotice(error.message, true);
    }
}

async function loadFollowing() {
    if (!state.token) return;
    try {
        const people = await api("/me/following");
        const container = $("#followingResults");
        if (!people.length) {
            container.innerHTML = '<p class="muted">你还没有关注其他用户。</p>';
            return;
        }

        container.innerHTML = people.map((person) => `
            <article class="person-card">
                <h3>${escapeHtml(person.nickname)}</h3>
                <p>@${escapeHtml(person.username)} · 用户 ID ${Number(person.id)}</p>
                <button class="button button-quiet unfollow-button"
                        type="button" data-user-id="${Number(person.id)}">
                    取消关注
                </button>
            </article>
        `).join("");
    } catch (error) {
        showNotice(error.message, true);
    }
}

async function loadFeed() {
    if (!state.token) return;
    try {
        const feed = await api("/me/feed");
        const container = $("#feedResults");
        if (!feed.items.length) {
            container.innerHTML = '<p class="muted">关注用户的评分和短评会显示在这里。</p>';
            return;
        }

        container.innerHTML = feed.items.map((item) => {
            const isRating = item.activity_type === "rating";
            return `
                <article class="feed-card">
                    <h3>${escapeHtml(item.nickname)} ${isRating ? "评分了" : "短评了"}《${escapeHtml(item.title)}》</h3>
                    ${isRating
                        ? `<p>评分 ${escapeHtml(item.score)} / 5 星</p>`
                        : `<p>${escapeHtml(item.content)}</p>`}
                    <p>${escapeHtml(new Date(item.created_at).toLocaleString())}
                       ${isRating ? "" : `· 点赞 ${Number(item.like_count)}`}</p>
                    <button class="button button-quiet open-work"
                            type="button" data-work-id="${Number(item.work_id)}">
                        查看作品
                    </button>
                </article>
            `;
        }).join("");
    } catch (error) {
        showNotice(error.message, true);
    }
}

$("#authMode").addEventListener("change", updateAuthView);

$("#authForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const mode = $("#authMode").value;
    const payload = {
        username: $("#username").value.trim(),
        password: $("#password").value,
    };
    if (mode === "register") {
        payload.nickname = $("#nickname").value.trim();
    }

    try {
        const result = await api(`/auth/${mode}`, {
            method: "POST",
            body: JSON.stringify(payload),
        });
        state.token = result.access_token;
        state.user = result.user;
        localStorage.setItem(STORAGE_TOKEN, state.token);
        localStorage.setItem(STORAGE_USER, JSON.stringify(state.user));
        $("#password").value = "";
        updateAuthView();
        showNotice(`欢迎，${state.user.nickname}。`);
        state.recordsOffset = 0;
        await Promise.all([loadLists(), loadFollowing(), loadFeed(), loadRecords()]);
        if (state.currentWorkId) {
            await openWork(state.currentWorkId);
        }
    } catch (error) {
        showNotice(error.message, true);
    }
});

$("#logoutButton").addEventListener("click", () => {
    state.token = null;
    state.user = null;
    state.lists = [];
    localStorage.removeItem(STORAGE_TOKEN);
    localStorage.removeItem(STORAGE_USER);
    updateAuthView();
    showNotice("已退出登录。");
});

$("#searchForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    state.rankingMode = false;
    state.offset = 0;
    await loadWorks();
});

$("#showAllWorks").addEventListener("click", async () => {
    state.rankingMode = false;
    state.offset = 0;
    await loadWorks();
});

$("#showTopRated").addEventListener("click", async () => {
    state.rankingMode = true;
    state.offset = 0;
    await loadWorks();
});

$("#previousPage").addEventListener("click", async () => {
    state.offset = Math.max(0, state.offset - PAGE_SIZE);
    await loadWorks();
});

$("#nextPage").addEventListener("click", async () => {
    if (state.totalOnPage === PAGE_SIZE) {
        state.offset += PAGE_SIZE;
        await loadWorks();
    }
});

$("#workResults").addEventListener("click", (event) => {
    const button = event.target.closest(".open-work");
    if (button) openWork(Number(button.dataset.workId));
});

$("#feedResults").addEventListener("click", (event) => {
    const button = event.target.closest(".open-work");
    if (button) openWork(Number(button.dataset.workId));
});

$("#closeDetail").addEventListener("click", () => {
    $("#workDetail").classList.add("hidden");
    state.currentWorkId = null;
});

$("#createListForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!requireLogin()) return;

    try {
        await api("/lists", {
            method: "POST",
            body: JSON.stringify({
                name: $("#listName").value.trim(),
                description: $("#listDescription").value.trim() || null,
            }),
        });
        $("#createListForm").reset();
        showNotice("书单已创建。");
        await loadLists();
    } catch (error) {
        showNotice(error.message, true);
    }
});

$("#refreshLists").addEventListener("click", loadLists);

$("#followForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!requireLogin()) return;

    const userId = Number($("#followUserId").value);
    try {
        await api(`/users/${userId}/follow`, { method: "POST" });
        $("#followForm").reset();
        showNotice("已关注该用户。");
        await Promise.all([loadFollowing(), loadFeed()]);
    } catch (error) {
        showNotice(error.message, true);
    }
});

$("#followingResults").addEventListener("click", async (event) => {
    const button = event.target.closest(".unfollow-button");
    if (!button) return;

    try {
        await api(`/users/${Number(button.dataset.userId)}/follow`, {
            method: "DELETE",
        });
        showNotice("已取消关注。");
        await Promise.all([loadFollowing(), loadFeed()]);
    } catch (error) {
        showNotice(error.message, true);
    }
});

$("#refreshFeed").addEventListener("click", loadFeed);

async function initialize() {
    updateAuthView();
    await Promise.all([checkHealth(), loadWorks()]);

    if (!state.token) return;

    try {
        state.user = await api("/auth/me");
        localStorage.setItem(STORAGE_USER, JSON.stringify(state.user));
        updateAuthView();
        await Promise.all([loadLists(), loadFollowing(), loadFeed(), loadRecords()]);
    } catch {
        state.token = null;
        state.user = null;
        localStorage.removeItem(STORAGE_TOKEN);
        localStorage.removeItem(STORAGE_USER);
        updateAuthView();
        showNotice("登录状态已失效，请重新登录。", true);
    }
}

initialize();
