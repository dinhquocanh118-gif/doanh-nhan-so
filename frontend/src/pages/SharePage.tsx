import { Check, Copy } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, errorMessage } from '../api'
import { Pass } from '../components/Pass'
import { TrustTag } from '../components/TrustTag'
import { useLoad } from '../hooks'
import { FIELD_ORDER, LABELS, shareUrl } from '../lib'
import { useToast } from '../toast'
import { Button, ErrorBox, Input, PageTitle, Spinner, Switch, Tile } from '../ui'
import type { FieldKey, OwnProfile } from '../types'

const PICKABLE = FIELD_ORDER.filter((k) => k !== 'name')

export function SharePage() {
  const toast = useToast()
  const { data, setData, error, loading, reload } = useLoad(() => api<OwnProfile>('/me/profile'))
  const [picked, setPicked] = useState<Set<FieldKey>>(new Set())
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!data) return
    const initial = data.published_keys.length
      ? data.published_keys
      : PICKABLE.filter((k) => k !== 'contact' && data.fields.find((f) => f.key === k)?.value)
    setPicked(new Set(initial))
    // chỉ khởi tạo khi tải xong hồ sơ, không ghi đè lựa chọn đang làm dở
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data?.id, data?.published_at])

  if (loading) return <Spinner />
  if (error || !data) return <ErrorBox message={error ?? 'Không tải được hồ sơ.'} onRetry={reload} />

  const field = (k: FieldKey) => data.fields.find((f) => f.key === k)!
  const name = field('name').value
  if (!name) {
    return (
      <div className="py-16 text-center text-muted">
        Hãy điền họ tên trước khi chia sẻ.
        <br />
        <Link to="/" className="text-brand underline-offset-2 hover:underline">
          Về hồ sơ
        </Link>
      </div>
    )
  }

  const link = data.share_id ? shareUrl(data.share_id) : null

  async function publish() {
    setBusy(true)
    try {
      await api(`/profiles/${data!.id}/publish`, { method: 'POST', body: { public_keys: [...picked] } })
      reload()
      toast(data!.share_id ? 'Đã cập nhật bản chia sẻ.' : 'Đã bắt đầu chia sẻ.')
    } catch (e) {
      toast(errorMessage(e), 'error')
    } finally {
      setBusy(false)
    }
  }

  async function toggle(enabled: boolean) {
    try {
      const p = await api<OwnProfile>(`/profiles/${data!.id}/sharing`, { method: 'PUT', body: { enabled } })
      setData(p)
      toast(enabled ? 'Đã bật chia sẻ.' : 'Đã tạm dừng chia sẻ.')
    } catch (e) {
      toast(errorMessage(e), 'error')
    }
  }

  async function copy() {
    if (!link) return
    try {
      await navigator.clipboard.writeText(link)
      toast('Đã chép liên kết.')
    } catch {
      toast('Không chép được, hãy chép thủ công.', 'error')
    }
  }

  return (
    <>
      <Pass
        name={name}
        role={field('role').value}
        company={field('company').value}
        verifiedCount={data.fields.filter((f) => f.key !== 'name' && f.tier === 'verified').length}
        updatedAt={data.published_at}
        qrValue={link ?? undefined}
        colorSeed={name}
      />
      <PageTitle
        title="Chia sẻ"
        hint="Đối tác chỉ thấy các mục bạn chọn, theo nội dung ở lần cập nhật gần nhất. Bạn đang gõ dở thì họ không thấy."
      />

      {link && (
        <Tile className="mb-4 space-y-3">
          <Switch checked={data.sharing} onChange={toggle} label={data.sharing ? 'Đang chia sẻ' : 'Đã tạm dừng'} />
          <p className="text-xs text-muted">
            Tạm dừng thì liên kết không mở được. Bật lại, liên kết và mã QR cũ dùng được tiếp.
          </p>
          <div className="flex gap-2">
            <Input readOnly value={link} aria-label="Liên kết chia sẻ" onFocus={(e) => e.currentTarget.select()} />
            <Button variant="outline" small onClick={copy} aria-label="Chép liên kết">
              <Copy size={16} aria-hidden="true" />
            </Button>
          </div>
        </Tile>
      )}

      <h2 className="mb-2 mt-5 text-sm text-muted">Mục hiển thị</h2>
      <div className="space-y-2">
        <Tile className="flex items-center justify-between opacity-70">
          <span className="text-[15px]">{LABELS.name}</span>
          <span className="text-xs text-muted">luôn hiện</span>
        </Tile>
        {PICKABLE.map((k) => {
          const f = field(k)
          const empty = !f.value
          const on = picked.has(k)
          return (
            <label
              key={k}
              className={`flex items-center gap-3 rounded-2xl bg-surface p-3.5 ${empty ? 'opacity-50' : 'cursor-pointer'}`}
            >
              <input
                type="checkbox"
                disabled={empty}
                checked={on && !empty}
                onChange={(e) => {
                  const next = new Set(picked)
                  if (e.target.checked) next.add(k)
                  else next.delete(k)
                  setPicked(next)
                }}
                className="peer sr-only"
              />
              <span
                aria-hidden="true"
                className="grid size-6 shrink-0 place-items-center rounded-full border border-line text-black peer-checked:border-brand peer-checked:bg-brand peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-brand"
              >
                {on && !empty && <Check size={16} />}
              </span>
              <span className="flex-1 text-[15px]">{LABELS[k]}</span>
              {empty ? <span className="text-xs text-muted">chưa có nội dung</span> : <TrustTag tier={f.tier} />}
            </label>
          )
        })}
      </div>

      <Button className="mt-5 w-full" disabled={busy} onClick={publish}>
        {data.share_id ? 'Cập nhật bản chia sẻ' : 'Bắt đầu chia sẻ'}
      </Button>
    </>
  )
}
