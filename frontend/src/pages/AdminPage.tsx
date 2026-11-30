import { useState } from 'react'
import { api, errorMessage } from '../api'
import { TrustTag } from '../components/TrustTag'
import { useAuth } from '../auth'
import { useLoad } from '../hooks'
import { LABELS } from '../lib'
import { useToast } from '../toast'
import { Button, ErrorBox, PageTitle, Spinner, Tile } from '../ui'
import type { OrgMembers, OrgSummary } from '../types'

function OrgSection({ org }: { org: OrgSummary }) {
  const toast = useToast()
  const { data, error, loading, reload } = useLoad(() => api<OrgMembers>(`/organizations/${org.id}/members`))
  const [busy, setBusy] = useState<string | null>(null)

  async function run(key: string, path: string, body: unknown, done: string) {
    setBusy(key)
    try {
      await api(`/organizations/${org.id}/members/${path}`, { method: 'POST', body })
      reload()
      toast(done)
    } catch (e) {
      toast(errorMessage(e), 'error')
    } finally {
      setBusy(null)
    }
  }

  if (loading) return <Spinner />
  if (error || !data) return <ErrorBox message={error ?? 'Không tải được tổ chức.'} onRetry={reload} />

  return (
    <section className="mb-8">
      <h2 className="text-xl">{data.name}</h2>
      <p className="mt-1 text-sm text-muted">
        Mã mời{' '}
        <code className="rounded-md bg-brand/15 px-2 py-0.5 font-medium text-brand">{org.invite_code ?? 'chưa có'}</code>
        {' · '}
        {data.members.length} thành viên
      </p>

      {data.pending.length > 0 && (
        <>
          <h3 className="mb-2 mt-5 text-sm text-muted">Chờ duyệt ({data.pending.length})</h3>
          <div className="space-y-2">
            {data.pending.map((m) => (
              <Tile key={m.id} className="flex items-center justify-between gap-3">
                <strong className="font-medium">{m.name || 'Chưa có tên'}</strong>
                <span className="flex gap-2">
                  <Button
                    small
                    disabled={busy === `a-${m.id}`}
                    onClick={() => run(`a-${m.id}`, `${m.id}/review`, { approve: true }, 'Đã duyệt thành viên.')}
                  >
                    Duyệt
                  </Button>
                  <Button
                    small
                    variant="outline"
                    disabled={busy === `a-${m.id}`}
                    onClick={() => run(`a-${m.id}`, `${m.id}/review`, { approve: false }, 'Đã từ chối.')}
                  >
                    Từ chối
                  </Button>
                </span>
              </Tile>
            ))}
          </div>
        </>
      )}

      <h3 className="mb-2 mt-5 text-sm text-muted">Thành viên</h3>
      {data.members.length === 0 ? (
        <p className="py-8 text-center text-sm text-muted">Chưa có thành viên.</p>
      ) : (
        <div className="space-y-2">
          {data.members.map((m) => (
            <Tile key={m.id}>
              <h4 className="mb-1 text-[15px]">{m.name || 'Chưa có tên'}</h4>
              {m.fields.filter((f) => f.value).length === 0 && (
                <p className="text-sm text-muted">Chưa có mục nào để xác nhận.</p>
              )}
              {m.fields
                .filter((f) => f.value)
                .map((f) => (
                  <div key={f.key} className="flex items-start justify-between gap-3 border-t border-line py-2.5 first:border-t-0">
                    <div className="min-w-0">
                      <div className="text-xs text-muted">{LABELS[f.key]}</div>
                      <div className="whitespace-pre-line break-words text-[15px]">{f.value}</div>
                    </div>
                    {f.tier === 'verified' ? (
                      <TrustTag tier="verified" />
                    ) : (
                      <Button
                        small
                        variant="outline"
                        disabled={busy === `v-${m.id}-${f.key}`}
                        onClick={() =>
                          run(
                            `v-${m.id}-${f.key}`,
                            `${m.id}/verifications`,
                            { field_key: f.key, seen_value: f.value },
                            'Đã xác nhận.',
                          )
                        }
                      >
                        Xác nhận
                      </Button>
                    )}
                  </div>
                ))}
            </Tile>
          ))}
        </div>
      )}
    </section>
  )
}

export function AdminPage() {
  const { isAdmin } = useAuth()
  const { data, error, loading, reload } = useLoad(() => api<OrgSummary[]>('/organizations/mine'))

  if (loading) return <Spinner />
  if (error || !data) return <ErrorBox message={error ?? 'Không tải được danh sách.'} onRetry={reload} />
  if (!isAdmin || data.length === 0) {
    return <p className="py-16 text-center text-muted">Bạn chưa quản trị tổ chức nào.</p>
  }
  return (
    <>
      <PageTitle title="Quản trị" hint="Xác nhận từng mục của thành viên để đối tác tin hơn." />
      {data.map((o) => (
        <OrgSection key={o.id} org={o} />
      ))}
    </>
  )
}
