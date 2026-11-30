import { useState, type FormEvent } from 'react'
import { api, errorMessage } from '../api'
import { useLoad } from '../hooks'
import { useToast } from '../toast'
import { Button, ErrorBox, Input, PageTitle, Spinner, Tile } from '../ui'
import type { OwnProfile } from '../types'

export function OrgPage() {
  const toast = useToast()
  const { data, error, loading, reload } = useLoad(() => api<OwnProfile>('/me/profile'))
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [sentTo, setSentTo] = useState<string | null>(null)

  if (loading) return <Spinner />
  if (error || !data) return <ErrorBox message={error ?? 'Không tải được hồ sơ.'} onRetry={reload} />

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    try {
      const r = await api<{ organization: string }>('/organizations/join', {
        method: 'POST',
        body: { profile_id: data!.id, invite_code: code.trim() },
      })
      setSentTo(r.organization)
      setCode('')
    } catch (err) {
      toast(errorMessage(err), 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageTitle
        title="Tổ chức"
        hint="Tham gia tổ chức của bạn để được xác nhận thông tin. Đối tác sẽ thấy nhãn “Đã xác nhận” kèm tên tổ chức."
      />
      <Tile>
        <form onSubmit={submit} className="space-y-3">
          <label htmlFor="code" className="block text-xs text-muted">
            Mã mời
          </label>
          <Input
            id="code"
            required
            autoComplete="off"
            placeholder="Do quản trị tổ chức cung cấp"
            value={code}
            onChange={(e) => setCode(e.target.value)}
          />
          <Button type="submit" disabled={busy} className="w-full">
            Gửi yêu cầu tham gia
          </Button>
        </form>
      </Tile>
      {sentTo && (
        <p className="mt-4 rounded-2xl bg-brand/15 p-3.5 text-sm text-[#7cf0a6]">
          Đã gửi yêu cầu tới {sentTo}. Chờ quản trị viên duyệt.
        </p>
      )}
    </>
  )
}
