import { FileUp } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError, errorMessage } from '../api'
import { Pass } from '../components/Pass'
import { TrustTag } from '../components/TrustTag'
import { useLoad } from '../hooks'
import { LABELS, MULTILINE } from '../lib'
import { useToast } from '../toast'
import { AutoTextarea, ErrorBox, Input, PageTitle, Spinner, Tile } from '../ui'
import type { OwnField, OwnProfile, Tier } from '../types'

interface PatchResult {
  key: OwnField['key']
  value: string
  tier: Tier
  summary: string | null
}

function EditableTile({
  field,
  profileId,
  onSaved,
  onConflict,
}: {
  field: OwnField
  profileId: string
  onSaved: (r: PatchResult) => void
  onConflict: () => void
}) {
  const toast = useToast()
  const [text, setText] = useState(field.value)
  const saved = useRef(field.value) // nội dung đã lưu gần nhất, gửi kèm để phát hiện sửa chồng
  useEffect(() => {
    setText(field.value)
    saved.current = field.value
  }, [field.value])

  async function commit() {
    if (text.trim() === saved.current.trim()) return
    try {
      const r = await api<PatchResult>(`/profiles/${profileId}/fields/${field.key}`, {
        method: 'PATCH',
        body: { value: text, base_value: saved.current },
      })
      saved.current = r.value
      setText(r.value)
      onSaved(r)
      toast(`Đã lưu ${LABELS[field.key].toLowerCase()}`)
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        onConflict()
        toast('Mục này vừa được sửa ở nơi khác. Đã tải lại nội dung mới nhất.', 'error')
      } else toast(errorMessage(e), 'error')
    }
  }

  const id = `f-${field.key}`
  return (
    <Tile>
      <div className="mb-2 flex items-center justify-between gap-3">
        <label htmlFor={id} className="text-xs text-muted">
          {LABELS[field.key]}
        </label>
        <TrustTag tier={field.tier} />
      </div>
      {MULTILINE.has(field.key) ? (
        <AutoTextarea id={id} value={text} onChange={(e) => setText(e.target.value)} onBlur={commit} />
      ) : (
        <Input id={id} value={text} onChange={(e) => setText(e.target.value)} onBlur={commit} />
      )}
      {field.summary && (
        <p className="mt-2 text-xs text-muted">
          <span className="text-white/80">Tóm tắt do AI:</span> {field.summary}
        </p>
      )}
      {field.tier === 'verified' && (
        <p className="mt-2 text-xs text-amber">
          {field.verified_by} đã xác nhận mục này. Sửa nội dung sẽ làm mất xác nhận.
        </p>
      )}
    </Tile>
  )
}

export function ProfilePage() {
  const { data, setData, error, loading, reload } = useLoad(() => api<OwnProfile>('/me/profile'))

  if (loading) return <Spinner />
  if (error || !data) return <ErrorBox message={error ?? 'Không tải được hồ sơ.'} onRetry={reload} />

  const value = (key: string) => data.fields.find((f) => f.key === key)?.value ?? ''
  const verified = data.fields.filter((f) => f.key !== 'name' && f.tier === 'verified').length

  function applySaved(r: PatchResult) {
    // Dạng hàm: hai lần lưu về gần nhau không được ghi đè lên nhau.
    setData(
      (prev) =>
        prev && {
          ...prev,
          fields: prev.fields.map((f) =>
            f.key === r.key
              ? { ...f, value: r.value, tier: r.tier, summary: r.summary, verified_by: r.tier === 'verified' ? f.verified_by : null }
              : f,
          ),
        },
    )
  }

  return (
    <>
      <Pass
        name={value('name')}
        role={value('role')}
        company={value('company')}
        verifiedCount={verified}
        colorSeed={value('name')}
      />
      <PageTitle title="Hồ sơ của tôi" hint="Mỗi mục tự lưu khi bạn rời khỏi ô nhập." />
      <Link
        to="/import"
        className="mb-3 inline-flex items-center gap-2 rounded-full border border-line px-4 py-2 text-sm hover:bg-white/5"
      >
        <FileUp size={16} aria-hidden="true" />
        Nhập từ tài liệu
      </Link>
      <div className="space-y-2">
        {data.fields.map((f) => (
          <EditableTile key={f.key} field={f} profileId={data.id} onSaved={applySaved} onConflict={reload} />
        ))}
      </div>
    </>
  )
}
