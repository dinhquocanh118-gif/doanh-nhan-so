import type { FieldKey, Tier } from './types'

export const FIELD_ORDER: FieldKey[] = [
  'name',
  'role',
  'company',
  'bio',
  'skills',
  'experience',
  'education',
  'credentials',
  'projects',
  'goals',
  'contact',
]

export const LABELS: Record<FieldKey, string> = {
  name: 'Họ và tên',
  role: 'Chức danh',
  company: 'Doanh nghiệp',
  bio: 'Giới thiệu',
  skills: 'Năng lực',
  experience: 'Kinh nghiệm',
  education: 'Học vấn',
  credentials: 'Chứng chỉ và giải thưởng',
  projects: 'Dự án',
  goals: 'Nhu cầu hợp tác',
  contact: 'Liên hệ',
}

export const MULTILINE = new Set<FieldKey>(['bio', 'skills', 'experience', 'education', 'credentials', 'projects', 'goals'])

export const TIER_LABEL: Record<Tier, string> = {
  self_declared: 'Tự khai',
  documented: 'Có tài liệu',
  verified: 'Đã xác nhận',
}

export const fmtDate = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleDateString('vi-VN') : '')

export const shareUrl = (shareId: string) => `${location.origin}${location.pathname}#/p/${shareId}`

/** Chữ viết tắt cho ảnh đại diện: hai chữ cuối của tên ("Trần Minh Anh" thành "MA"). */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean)
  if (words.length === 0) return '?'
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase()
  return (words[words.length - 2][0] + words[words.length - 1][0]).toUpperCase()
}

const PASS_COLORS = ['#14513E', '#2E2A6B', '#7A3B22', '#2B2B2E']

/** Màu thẻ ổn định theo chuỗi gốc (tên hoặc mã), để mỗi hồ sơ luôn cùng một màu. */
export function passColor(seed: string): string {
  let h = 0
  for (const ch of seed) h = (h * 31 + ch.charCodeAt(0)) >>> 0
  return PASS_COLORS[h % PASS_COLORS.length]
}

export const splitList = (value: string) =>
  value
    .split(/[,;\n]/)
    .map((s) => s.trim())
    .filter(Boolean)

const esc = (s: string) => s.replace(/\\/g, '\\\\').replace(/\n/g, '\\n').replace(/,/g, '\\,').replace(/;/g, '\\;')

export function buildVCard(p: { name: string; role?: string; company?: string; contact?: string }): string {
  const lines = ['BEGIN:VCARD', 'VERSION:3.0', `FN:${esc(p.name)}`]
  if (p.company) lines.push(`ORG:${esc(p.company)}`)
  if (p.role) lines.push(`TITLE:${esc(p.role)}`)
  const email = p.contact?.match(/[\w.%+-]+@[\w.-]+\.[a-z]{2,}/i)?.[0]
  const phone = p.contact?.match(/\+?\d[\d\s.()-]{7,}\d/)?.[0]
  if (email) lines.push(`EMAIL:${email}`)
  if (phone) lines.push(`TEL:${phone.trim()}`)
  lines.push('END:VCARD')
  return lines.join('\r\n')
}

export function downloadVCard(card: string, name: string) {
  const blob = new Blob([card], { type: 'text/vcard;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${name.trim().replace(/\s+/g, '-').toLowerCase() || 'lien-he'}.vcf`
  a.click()
  URL.revokeObjectURL(url)
}
