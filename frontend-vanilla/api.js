import { API_BASE } from './config.js';

// Phiên đăng nhập: token do backend cấp, lưu trong trình duyệt.
export const getToken = () => localStorage.getItem('dns_token') || '';
export const getUser = () => localStorage.getItem('dns_username') || '';
export function setSession(session) {
  if (session) {
    localStorage.setItem('dns_token', session.token);
    localStorage.setItem('dns_username', session.username);
  } else {
    localStorage.removeItem('dns_token');
    localStorage.removeItem('dns_username');
  }
}

export class SessionExpired extends Error {}

export async function api(path, { method = 'GET', body, auth = true } = {}) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (auth && getToken()) headers.Authorization = `Bearer ${getToken()}`;
  let res;
  try {
    res = await fetch(API_BASE + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error('Không kết nối được máy chủ. Hãy kiểm tra backend đã chạy chưa.');
  }
  if (res.status === 204) return null;
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* phản hồi không phải JSON */
  }
  if (res.status === 401 && auth) {
    setSession(null);
    throw new SessionExpired('Phiên đăng nhập đã hết hạn.');
  }
  if (!res.ok) {
    const d = data?.detail;
    const err = new Error(typeof d === 'string' ? d : res.status >= 500 ? 'Máy chủ đang gặp sự cố.' : 'Dữ liệu chưa hợp lệ.');
    err.status = res.status;
    throw err;
  }
  return data;
}
