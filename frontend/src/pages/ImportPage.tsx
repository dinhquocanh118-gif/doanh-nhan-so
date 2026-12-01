import { FileUp } from 'lucide-react'
import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, errorMessage } from '../api'
import { FieldValue } from '../components/FieldValue'
import { TrustTag } from '../components/TrustTag'
import { useToast } from '../toast'
import { Button, PageTitle, Tile } from '../ui'
import type { ImportResult, Proposal } from '../types'

const MAX_MB = 5

type Mode = 'replace' | 'append'
interface Choice {
  selected: boolean
  mode: Mode
}

/** Đọc tài liệu và ĐỀ XUẤT nội dung cho từng mục. Chưa có gì được ghi cho tới khi bạn bấm áp dụng. */
export function ImportPage() {
  const toast = useToast()
  const navigate = useNavigate()
  const input = useRef<HTMLInputElement>(null)
  const [consent, setConsent] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<ImportResult | null>(null)
  const [choices, setChoices] = useState<Record<string, Choice>>({})

  function pick(f: File | null) {
    setError(null)
    if (f && f.size > MAX_MB * 1024 * 1024) {
      setFile(null)
      setError(`Tệp quá lớn (tối đa ${MAX_MB} MB).`)
      return
    }
    setFile(f)
  }

  async function read() {
    if (!file || !consent || busy) return
    setBusy(true)
    setError(null)
    setResult(null)
    try {
      const form = new FormData()
      form.append('file', file)
      form.append('consent', 'true')
      const r = await api<ImportResult>('/me/profile/import', { method: 'POST', body: form })
      setResult(r)
      setChoices(Object.fromEntries(r.proposals.map((p) => [p.key, { selected: !p.current.trim(), mode: 'replace' as Mode }])))
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  const picked = result?.proposals.filter((p) => choices[p.key]?.selected) ?? []

  async function apply() {
    if (!picked.length || busy) return
    setBusy(true)
    let done = 0
    const failed: string[] = []
    for (const p of picked) {
      const append = choices[p.key].mode === 'append' && p.current.trim()
      try {
        await api(`/profiles/${await profileId()}/fields/${p.key}`, {
          method: 'PATCH',
          body: {
            value: append ? `${p.current}\n${p.value}` : p.value,
            base_value: p.current,
            // Nối thêm thì tóm tắt cũ không còn đúng, để máy chủ tự bỏ.
            ...(append || !p.summary ? {} : { summary: p.summary }),
          },
        })
        done++
      } catch (e) {
        failed.push(`${p.label}: ${errorMessage(e)}`)
      }
    }
    setBusy(false)
    if (failed.length) {
      setError(`Chưa lưu được ${failed.length} mục. ${failed.join(' ')}`)
      toast(`Đã lưu ${done} mục`)
      return
    }
    toast(`Đã lưu ${done} mục vào bản nháp`)
    navigate('/')
  }

  return (
    <>
      <PageTitle
        title="Nhập từ tài liệu"
        hint="AI đọc CV của bạn và chọn nội dung cho từng mục. Bạn xem và chọn trước khi lưu."
      />

      {!result && (
        <Tile>
          <input
            ref={input}
            type="file"
            accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            className="sr-only"
            aria-label="Chọn tệp CV"
            onChange={(e) => pick(e.target.files?.[0] ?? null)}
          />
          <Button variant="outline" className="w-full" onClick={() => input.current?.click()}>
            <FileUp size={18} aria-hidden="true" />
            {file ? file.name : 'Chọn tệp PDF hoặc DOCX'}
          </Button>
          <p className="mt-2 text-xs text-muted">Tệp có chữ (không phải ảnh scan), tối đa {MAX_MB} MB và 20 trang.</p>

          <label className="mt-4 flex cursor-pointer items-start gap-3 text-sm">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
              className="mt-0.5 size-5 shrink-0 accent-[#1ed760]"
            />
            <span>
              Tôi đồng ý gửi nội dung tài liệu này cho nhà cung cấp AI để đọc. Danhfolio không lưu tệp và không lưu
              nội dung đã đọc.
            </span>
          </label>

          {error && <p className="mt-3 text-sm text-danger">{error}</p>}
          <Button className="mt-4 w-full" disabled={!file || !consent || busy} onClick={read}>
            {busy ? 'Đang đọc tài liệu…' : 'Đọc tài liệu'}
          </Button>
        </Tile>
      )}

      {result && (
        <>
          {result.truncated && (
            <p className="mb-2 rounded-xl bg-surface p-3 text-sm text-amber">
              Tài liệu dài nên chỉ phần đầu được đọc. Phần sau có thể chưa có trong các mục dưới đây.
            </p>
          )}
          {result.proposals.length === 0 && (
            <Tile>
              <p className="text-[15px]">Không tìm thấy nội dung phù hợp trong tài liệu này.</p>
            </Tile>
          )}
          <div className="space-y-2">
            {result.proposals.map((p) => (
              <ProposalTile
                key={p.key}
                p={p}
                choice={choices[p.key]}
                onChange={(c) => setChoices((prev) => ({ ...prev, [p.key]: c }))}
              />
            ))}
          </div>
          {error && <p className="mt-3 text-sm text-danger">{error}</p>}
          <div className="mt-4 flex gap-2">
            <Button variant="outline" className="flex-1" onClick={() => setResult(null)} disabled={busy}>
              Làm lại
            </Button>
            <Button className="flex-1" onClick={apply} disabled={!picked.length || busy}>
              {busy ? 'Đang lưu…' : `Lưu ${picked.length} mục`}
            </Button>
          </div>
          <p className="mt-3 text-center text-xs text-muted">
            Nội dung lưu vào bản nháp ở mức <span className="text-white">Tự khai</span>. Bạn vẫn cần công bố lại để người
            khác thấy.
          </p>
        </>
      )}

      <p className="mt-6 text-center text-xs">
        <Link to="/" className="text-muted underline-offset-2 hover:text-white hover:underline">
          Quay về hồ sơ
        </Link>
      </p>
    </>
  )
}

let cachedProfileId: string | null = null
async function profileId(): Promise<string> {
  if (!cachedProfileId) cachedProfileId = (await api<{ id: string }>('/me/profile')).id
  return cachedProfileId
}

function ProposalTile({ p, choice, onChange }: { p: Proposal; choice: Choice; onChange: (c: Choice) => void }) {
  const hasCurrent = p.current.trim() !== ''
  const id = `imp-${p.key}`
  return (
    <Tile>
      <label htmlFor={id} className="flex cursor-pointer items-center justify-between gap-3">
        <h2 className="text-lg">{p.label}</h2>
        <input
          id={id}
          type="checkbox"
          checked={choice.selected}
          onChange={(e) => onChange({ ...choice, selected: e.target.checked })}
          className="size-5 shrink-0 accent-[#1ed760]"
          aria-label={`Nhận mục ${p.label}`}
        />
      </label>
      <FieldValue fieldKey={p.key} value={p.value} summary={p.summary} />

      {hasCurrent && (
        <div className="mt-3 rounded-xl bg-surface-2 p-3 text-sm">
          <p className="text-muted">Mục này đang có nội dung.</p>
          <div className="mt-2 flex gap-4">
            {(['replace', 'append'] as const).map((m) => (
              <label key={m} className="flex cursor-pointer items-center gap-2">
                <input
                  type="radio"
                  name={`mode-${p.key}`}
                  checked={choice.mode === m}
                  onChange={() => onChange({ ...choice, mode: m })}
                  className="size-4 accent-[#1ed760]"
                />
                {m === 'replace' ? 'Thay thế' : 'Nối thêm'}
              </label>
            ))}
          </div>
          {p.current_tier === 'verified' && choice.selected && choice.mode === 'replace' && (
            <p className="mt-2 flex items-center gap-2 text-amber">
              <TrustTag tier="verified" />
              Thay thế sẽ làm mất xác nhận của tổ chức.
            </p>
          )}
          {p.current_tier === 'verified' && choice.selected && choice.mode === 'append' && (
            <p className="mt-2 text-amber">Nối thêm cũng làm đổi nội dung nên sẽ mất xác nhận.</p>
          )}
        </div>
      )}
    </Tile>
  )
}
