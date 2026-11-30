import { api, getToken, getUser, setSession, SessionExpired } from './api.js';

const LABELS = {
  name: 'Họ và tên',
  role: 'Chức danh',
  company: 'Doanh nghiệp',
  bio: 'Giới thiệu',
  skills: 'Năng lực',
  experience: 'Kinh nghiệm',
  projects: 'Dự án',
  goals: 'Nhu cầu hợp tác',
  contact: 'Liên hệ',
};
const MULTILINE = new Set(['bio', 'skills', 'experience', 'projects', 'goals']);
const TIER = { self_declared: 'Tự khai', documented: 'Có tài liệu', verified: 'Đã xác nhận' };

const $ = (sel, root = document) => root.querySelector(sel);
const esc = (s) =>
  String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const fmtDate = (iso) => (iso ? new Date(iso).toLocaleDateString('vi-VN') : '');
const badge = (tier, by) =>
  `<span class="badge ${tier}">${TIER[tier]}${tier === 'verified' && by ? ' · ' + esc(by) : ''}</span>`;

const app = $('#app');
const top = $('#top');
let isAdmin = false;

function setStatus(text, error = false) {
  const el = $('#status');
  if (!el) return;
  el.textContent = text;
  el.className = 'status' + (error ? ' error' : '');
}

// ---------------------------------------------------------------- khung

function renderTop(active) {
  const link = (href, text) => `<a href="${href}" ${active === href ? 'aria-current="page"' : ''}>${text}</a>`;
  top.innerHTML = `<div class="bar">
    <a class="brand" href="#/">Danhfolio</a>
    <nav>${link('#/', 'Hồ sơ')}${link('#/share', 'Chia sẻ')}${link('#/org', 'Tổ chức')}${
      isAdmin ? link('#/admin', 'Quản trị') : ''
    }</nav>
    <button class="link" data-act="logout" title="Đăng xuất">${esc(getUser())} · Thoát</button>
  </div>`;
}

function viewLogin(mode = 'login') {
  const register = mode === 'register';
  top.innerHTML = `<div class="bar"><span class="brand">Danhfolio</span></div>`;
  app.innerHTML = `<h1>${register ? 'Tạo tài khoản' : 'Đăng nhập'}</h1>
    <form id="login" class="card" data-mode="${mode}">
      <div class="field"><label for="u">Tên đăng nhập</label>
      <input id="u" required autocomplete="username" autocapitalize="none" pattern="[A-Za-z0-9._\-]{3,32}" title="3 đến 32 ký tự: chữ không dấu, số, . _ -">
      ${register ? '<div class="hint">3 đến 32 ký tự: chữ không dấu, số, . _ -</div>' : ''}</div>
      <div class="field"><label for="pw">Mật khẩu</label>
      <input id="pw" type="password" required minlength="${register ? 8 : 1}" autocomplete="${register ? 'new-password' : 'current-password'}">
      ${register ? '<div class="hint">Ít nhất 8 ký tự.</div>' : ''}</div>
      <button class="btn">${register ? 'Tạo tài khoản' : 'Đăng nhập'}</button>
    </form>
    <p class="muted">${
      register
        ? 'Đã có tài khoản? <a href="#/" data-act="to-login">Đăng nhập</a>'
        : 'Chưa có tài khoản? <a href="#/" data-act="to-register">Tạo tài khoản</a>'
    }</p>
    <div id="status" class="status"></div>`;
}

async function submitLogin(form) {
  const register = form.dataset.mode === 'register';
  const session = await api(register ? '/auth/register' : '/auth/login', {
    method: 'POST',
    auth: false,
    body: { username: $('#u').value.trim(), password: $('#pw').value },
  });
  setSession(session);
  location.hash = '#/';
  boot();
}

// ---------------------------------------------------------------- hồ sơ

async function viewProfile() {
  const p = await api('/me/profile');
  renderTop('#/');
  app.innerHTML = `<h1>Hồ sơ của tôi</h1>
    <p class="muted">Mỗi mục tự lưu khi bạn rời khỏi ô nhập.</p>
    ${p.fields
      .map(
        (f) => `<div class="field" data-key="${f.key}" data-value="${esc(f.value)}">
          <div class="field-head"><label for="f-${f.key}">${LABELS[f.key]}</label><span data-badge>${badge(f.tier, f.verified_by)}</span></div>
          ${
            MULTILINE.has(f.key)
              ? `<textarea id="f-${f.key}">${esc(f.value)}</textarea>`
              : `<input id="f-${f.key}" value="${esc(f.value)}">`
          }
          <div class="hint ${f.tier === 'verified' ? 'warn' : ''}" data-hint>${verifiedHint(f)}</div>
        </div>`,
      )
      .join('')}
    <div id="status" class="status"></div>`;
}

const verifiedHint = (f) =>
  f.tier === 'verified' ? `${esc(f.verified_by)} đã xác nhận mục này. Sửa nội dung sẽ làm mất xác nhận.` : '';

async function saveField(box) {
  const input = $('input, textarea', box);
  if (input.value.trim() === box.dataset.value.trim()) return;
  const key = box.dataset.key;
  try {
    const f = await api(`/profiles/${await profileId()}/fields/${key}`, {
      method: 'PATCH',
      body: { value: input.value, base_value: box.dataset.value },
    });
    box.dataset.value = f.value;
    input.value = f.value;
    $('[data-badge]', box).innerHTML = badge(f.tier, null);
    const hint = $('[data-hint]', box);
    hint.className = 'hint';
    hint.textContent = '';
    setStatus('Đã lưu ' + LABELS[key].toLowerCase() + '.');
  } catch (err) {
    if (err.status === 409) {
      // Mục này vừa được sửa ở nơi khác: tải lại để không ghi đè nhầm.
      await viewProfile();
      setStatus('Mục này vừa được sửa ở nơi khác. Đã tải lại nội dung mới nhất, hãy sửa lại nếu cần.', true);
    } else {
      setStatus(err.message, true);
    }
  }
}

let cachedProfileId = null;
async function profileId() {
  if (!cachedProfileId) cachedProfileId = (await api('/me/profile')).id;
  return cachedProfileId;
}

// ---------------------------------------------------------------- chia sẻ

const shareUrl = (id) => `${location.origin}${location.pathname}#/p/${id}`;

async function viewShare() {
  const p = await api('/me/profile');
  renderTop('#/share');
  const byKey = Object.fromEntries(p.fields.map((f) => [f.key, f]));
  if (!byKey.name.value) {
    app.innerHTML = `<h1>Chia sẻ</h1><div class="empty">Hãy điền họ tên trước.<br><a href="#/">Về hồ sơ</a></div>`;
    return;
  }
  const checked = (k) => (p.published_keys.length ? p.published_keys.includes(k) : k !== 'contact');
  const keys = Object.keys(LABELS).filter((k) => k !== 'name');
  app.innerHTML = `<h1>Chia sẻ</h1>
    <p class="muted">Đối tác chỉ thấy những mục bạn chọn, theo nội dung ở lần cập nhật gần nhất. Bạn đang gõ dở thì họ không thấy.</p>
    <h2>Mục hiển thị</h2>
    <div class="card">
      <div class="pick"><input type="checkbox" checked disabled id="p-name"><label for="p-name">${LABELS.name}</label><small>luôn hiện</small></div>
      ${keys
        .map((k) => {
          const empty = !byKey[k].value;
          return `<div class="pick"><input type="checkbox" id="p-${k}" data-pick="${k}" ${checked(k) && !empty ? 'checked' : ''} ${empty ? 'disabled' : ''}>
            <label for="p-${k}">${LABELS[k]}</label>${empty ? '<small>chưa có nội dung</small>' : `<span class="push">${badge(byKey[k].tier, null)}</span>`}</div>`;
        })
        .join('')}
    </div>
    <button class="btn" data-act="publish">${p.share_id ? 'Cập nhật bản chia sẻ' : 'Bắt đầu chia sẻ'}</button>
    <div id="status" class="status"></div>
    ${p.share_id ? sharePanel(p) : ''}`;
  if (p.share_id) drawQr(shareUrl(p.share_id));
}

function sharePanel(p) {
  const url = shareUrl(p.share_id);
  return `<h2>Liên kết</h2>
    <div class="card">
      <label class="switch"><input type="checkbox" id="sharing" ${p.sharing ? 'checked' : ''}><span class="track"></span><span id="sharing-text">${p.sharing ? 'Đang chia sẻ' : 'Đã tạm dừng'}</span></label>
      <p class="muted">Tạm dừng thì liên kết không mở được. Bật lại, liên kết và mã QR cũ dùng được tiếp. Bản chia sẻ cập nhật lần cuối ${fmtDate(p.published_at)}.</p>
      <div class="linkbox"><input readonly id="url" value="${esc(url)}" aria-label="Liên kết chia sẻ"><button class="btn secondary" data-act="copy">Chép</button></div>
      <div class="qr" id="qr"></div>
    </div>`;
}

function drawQr(url) {
  const box = $('#qr');
  if (!box) return;
  if (typeof qrcode !== 'function') {
    box.innerHTML = '<span class="muted">Không tải được mã QR (cần kết nối mạng).</span>';
    return;
  }
  const q = qrcode(0, 'M');
  q.addData(url);
  q.make();
  box.innerHTML = q.createSvgTag({ cellSize: 4, margin: 0, scalable: true });
}

async function publish() {
  const keys = [...document.querySelectorAll('[data-pick]:checked')].map((el) => el.dataset.pick);
  const id = await profileId();
  const res = await api(`/profiles/${id}/publish`, { method: 'POST', body: { public_keys: keys } });
  await viewShare();
  setStatus(res.share_id ? 'Đã cập nhật bản chia sẻ.' : '');
}

// ---------------------------------------------------------------- tổ chức (thành viên)

function viewOrg() {
  renderTop('#/org');
  app.innerHTML = `<h1>Tổ chức</h1>
    <p class="muted">Tham gia tổ chức của bạn để được xác nhận thông tin. Đối tác sẽ thấy nhãn “Đã xác nhận” kèm tên tổ chức.</p>
    <form id="join" class="card">
      <div class="field"><label for="code">Mã mời</label><input id="code" required autocomplete="off" placeholder="Do quản trị tổ chức cung cấp"></div>
      <button class="btn">Gửi yêu cầu tham gia</button>
      <div id="status" class="status"></div>
    </form>`;
}

async function joinOrg(code) {
  const res = await api('/organizations/join', { method: 'POST', body: { profile_id: await profileId(), invite_code: code } });
  setStatus(`Đã gửi yêu cầu tới ${res.organization}. Chờ quản trị viên duyệt.`);
  $('#code').value = '';
}

// ---------------------------------------------------------------- quản trị

async function viewAdmin() {
  renderTop('#/admin');
  const orgs = await api('/organizations/mine');
  if (!orgs.length) {
    app.innerHTML = `<h1>Quản trị</h1><div class="empty">Bạn chưa quản trị tổ chức nào.</div>`;
    return;
  }
  const blocks = [];
  for (const o of orgs) {
    const d = await api(`/organizations/${o.id}/members`);
    blocks.push(`<section data-org="${o.id}">
      <h1>${esc(d.name)}</h1>
      <p class="muted">Mã mời: <code class="invite">${esc(o.invite_code ?? 'chưa có')}</code> · ${d.members.length} thành viên</p>
      ${
        d.pending.length
          ? `<h2>Chờ duyệt (${d.pending.length})</h2><div class="card">${d.pending
              .map(
                (m) => `<div class="row between person"><strong>${esc(m.name || 'Chưa có tên')}</strong>
                <span class="row"><button class="btn small" data-act="review" data-pid="${m.id}" data-approve="1">Duyệt</button>
                <button class="btn small secondary" data-act="review" data-pid="${m.id}" data-approve="0">Từ chối</button></span></div>`,
              )
              .join('')}</div>`
          : ''
      }
      <h2>Thành viên</h2>
      ${
        d.members.length
          ? `<div class="card">${d.members.map(memberHtml).join('')}</div>`
          : '<div class="empty">Chưa có thành viên.</div>'
      }
    </section>`);
  }
  app.innerHTML = blocks.join('') + '<div id="status" class="status"></div>';
}

function memberHtml(m) {
  const lines = m.fields
    .filter((f) => f.value)
    .map(
      (f) => `<div class="line"><span class="k">${LABELS[f.key]}</span><span class="v">${esc(f.value)}</span>
        ${
          f.tier === 'verified'
            ? badge('verified', null)
            : `<button class="btn small secondary" data-act="verify" data-pid="${m.id}" data-key="${f.key}" data-seen="${esc(f.value)}">Xác nhận</button>`
        }</div>`,
    )
    .join('');
  return `<div class="person"><h3>${esc(m.name || 'Chưa có tên')}</h3>${lines || '<span class="muted">Chưa có mục nào để xác nhận.</span>'}</div>`;
}

// ---------------------------------------------------------------- trang đối tác (không cần đăng nhập)

async function viewPublic(shareId) {
  top.innerHTML = `<div class="bar"><a class="brand" href="#/">Danhfolio</a></div>`;
  try {
    const d = await api(`/public/${encodeURIComponent(shareId)}`, { auth: false });
    const [name, ...rest] = d.fields;
    app.innerHTML = `<div class="public">
      <h1>${esc(name.value)}</h1>
      ${rest
        .map(
          (f) => `<div class="item"><div class="label">${LABELS[f.key]}</div>
            <div class="value">${esc(f.value)}</div>
            <div class="who">${badge(f.tier, null)}${f.verified_by ? ` ${esc(f.verified_by)}, ${fmtDate(f.verified_at)}` : ''}</div></div>`,
        )
        .join('')}
      <p class="legend">“Đã xác nhận” nghĩa là một tổ chức đã xem và xác nhận đúng nội dung này. “Tự khai” là thông tin do chủ hồ sơ tự nhập.
      Cập nhật lần cuối ${fmtDate(d.published_at)}.</p></div>`;
  } catch {
    app.innerHTML = `<div class="empty"><h1>Không tìm thấy hồ sơ</h1>Liên kết có thể đã bị tắt hoặc không đúng.</div>`;
  }
}

// ---------------------------------------------------------------- điều hướng

async function route() {
  const hash = location.hash || '#/';
  const pub = hash.match(/^#\/p\/(.+)$/);
  if (pub) return viewPublic(pub[1]);
  if (!getToken()) return viewLogin();
  try {
    if (hash === '#/share') await viewShare();
    else if (hash === '#/org') viewOrg();
    else if (hash === '#/admin') await viewAdmin();
    else await viewProfile();
  } catch (err) {
    if (err instanceof SessionExpired) return viewLogin();
    renderTop(hash);
    app.innerHTML = `<div class="empty">${esc(err.message)}</div><div id="status" class="status"></div>`;
  }
}

async function boot() {
  cachedProfileId = null;
  if (getToken()) {
    try {
      isAdmin = (await api('/organizations/mine')).length > 0;
    } catch {
      isAdmin = false;
    }
  }
  route();
}

// ---------------------------------------------------------------- sự kiện

document.addEventListener('focusout', (e) => {
  const box = e.target.closest?.('.field[data-key]');
  if (box) saveField(box);
});

document.addEventListener('change', async (e) => {
  if (e.target.id !== 'sharing') return;
  try {
    const p = await api(`/profiles/${await profileId()}/sharing`, { method: 'PUT', body: { enabled: e.target.checked } });
    $('#sharing-text').textContent = p.sharing ? 'Đang chia sẻ' : 'Đã tạm dừng';
    setStatus(p.sharing ? 'Đã bật chia sẻ.' : 'Đã tạm dừng chia sẻ.');
  } catch (err) {
    e.target.checked = !e.target.checked;
    setStatus(err.message, true);
  }
});

document.addEventListener('submit', async (e) => {
  const form = e.target;
  if (form.id !== 'join' && form.id !== 'login') return;
  e.preventDefault();
  try {
    if (form.id === 'join') await joinOrg($('#code').value.trim());
    else await submitLogin(form);
  } catch (err) {
    setStatus(err.message, true);
  }
});

document.addEventListener('click', async (e) => {
  const el = e.target.closest('[data-act]');
  if (!el) return;
  const act = el.dataset.act;
  el.disabled = true;
  try {
    if (act === 'logout') {
      setSession(null);
      isAdmin = false;
      location.hash = '#/';
      return viewLogin();
    }
    if (act === 'to-login' || act === 'to-register') {
      e.preventDefault();
      return viewLogin(act === 'to-register' ? 'register' : 'login');
    }
    if (act === 'publish') await publish();
    if (act === 'copy') {
      await navigator.clipboard.writeText($('#url').value);
      setStatus('Đã chép liên kết.');
    }
    if (act === 'review' || act === 'verify') {
      const org = el.closest('[data-org]').dataset.org;
      if (act === 'review') {
        await api(`/organizations/${org}/members/${el.dataset.pid}/review`, { method: 'POST', body: { approve: el.dataset.approve === '1' } });
      } else {
        await api(`/organizations/${org}/members/${el.dataset.pid}/verifications`, {
          method: 'POST',
          body: { field_key: el.dataset.key, seen_value: el.dataset.seen },
        });
      }
      await viewAdmin();
      setStatus(act === 'review' ? 'Đã cập nhật danh sách.' : 'Đã xác nhận.');
      return;
    }
  } catch (err) {
    setStatus(err.message, true);
  } finally {
    el.disabled = false;
  }
});

window.addEventListener('hashchange', route);
boot();
