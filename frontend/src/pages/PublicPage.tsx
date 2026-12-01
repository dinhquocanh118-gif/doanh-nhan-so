import { Download, Share2 } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { api, errorMessage } from '../api'
import { AskBox } from '../components/AskBox'
import { Pass } from '../components/Pass'
import { TrustTag } from '../components/TrustTag'
import { useLoad } from '../hooks'
import { buildVCard, downloadVCard, fmtDate, LABELS, shareUrl, splitList } from '../lib'
import { useToast } from '../toast'
import { Button, Spinner, Tile } from '../ui'
import type { FieldKey, PublicProfile } from '../types'

const BODY_ORDER: FieldKey[] = ['role', 'company', 'bio', 'skills', 'experience', 'projects', 'goals', 'contact']

/** Trang đối tác mở bằng liên kết hoặc quét QR. Không cần đăng nhập. */
export function PublicPage() {
  const { shareId = '' } = useParams()
  const toast = useToast()
  const { data, error, loading } = useLoad(
    () => api<PublicProfile>(`/public/${encodeURIComponent(shareId)}`, { auth: false }),
    [shareId],
  )

  if (loading) return <Spinner />
  if (error || !data) {
    return (
      <div className="mx-auto max-w-sm px-6 py-24 text-center">
        <h1 className="text-2xl">Không tìm thấy hồ sơ</h1>
        <p className="mt-2 text-sm text-muted">Liên kết có thể đã bị tắt hoặc không đúng.</p>
      </div>
    )
  }

  const byKey = new Map(data.fields.map((f) => [f.key, f]))
  const name = byKey.get('name')?.value ?? ''
  const verifiedCount = data.fields.filter((f) => f.key !== 'name' && f.tier === 'verified').length
  const link = shareUrl(shareId)

  async function share() {
    try {
      if (navigator.share) await navigator.share({ title: name, url: link })
      else {
        await navigator.clipboard.writeText(link)
        toast('Đã chép liên kết.')
      }
    } catch (e) {
      if (!(e instanceof DOMException && e.name === 'AbortError')) toast(errorMessage(e), 'error')
    }
  }

  return (
    <div className="mx-auto min-h-dvh w-full max-w-lg px-4 pb-16 pt-4">
      <Pass
        name={name}
        role={byKey.get('role')?.value}
        company={byKey.get('company')?.value}
        verifiedCount={verifiedCount}
        updatedAt={data.published_at}
        qrValue={link}
        colorSeed={name}
      />
      <div className="my-4 flex gap-2">
        <Button
          className="flex-1"
          onClick={() =>
            downloadVCard(
              buildVCard({
                name,
                role: byKey.get('role')?.value,
                company: byKey.get('company')?.value,
                contact: byKey.get('contact')?.value,
              }),
              name,
            )
          }
        >
          <Download size={18} aria-hidden="true" />
          Lưu liên hệ
        </Button>
        <Button variant="outline" className="flex-1" onClick={share}>
          <Share2 size={18} aria-hidden="true" />
          Chia sẻ
        </Button>
      </div>

      <AskBox shareId={shareId} />

      <div className="space-y-2">
        {BODY_ORDER.map((key) => {
          const f = byKey.get(key)
          if (!f) return null
          return (
            <Tile key={key}>
              <div className="flex items-center justify-between gap-3">
                <span className="text-xs text-muted">{LABELS[key]}</span>
                <TrustTag tier={f.tier} />
              </div>
              {key === 'skills' ? (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {splitList(f.value).map((s) => (
                    <span key={s} className="rounded-full bg-surface-2 px-3 py-1 text-[13px]">
                      {s}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="mt-0.5 whitespace-pre-line break-words text-[15px]">{f.value}</p>
              )}
              {f.tier === 'verified' && f.verified_by && (
                <p className="mt-1 text-xs text-muted">
                  {f.verified_by}
                  {f.verified_at && ` · ${fmtDate(f.verified_at)}`}
                </p>
              )}
            </Tile>
          )
        })}
      </div>

      <p className="mt-6 text-center text-xs text-muted">
        <span className="text-brand">Đã xác nhận</span>: một tổ chức đã xem và xác nhận nội dung này. <span className="text-amber">Có tài liệu</span>: kèm
        tài liệu nguồn. Tự khai: do chủ hồ sơ nhập.
      </p>
      <p className="mt-4 text-center text-xs">
        <Link to="/login" className="text-muted underline-offset-2 hover:text-white hover:underline">
          Tạo hồ sơ của bạn trên Danhfolio
        </Link>
      </p>
    </div>
  )
}

