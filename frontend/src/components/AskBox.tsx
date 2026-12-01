import { Sparkles } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { api, errorMessage } from '../api'
import { LABELS } from '../lib'
import { Button, Input, Tile } from '../ui'
import type { AskAnswer, AskSource } from '../types'
import { TrustTag } from './TrustTag'

const MAX = 300

function Attribution({ tier, by }: { tier: AskSource['tier']; by: string | null }) {
  return (
    <span className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5">
      <TrustTag tier={tier} />
      {by && <span className="text-xs text-muted">{by}</span>}
    </span>
  )
}

/** Hỏi đáp trên hồ sơ công khai. Mỗi ý luôn kèm mức tin cậy do máy chủ gắn, không do AI tự nói. */
export function AskBox({ shareId }: { shareId: string }) {
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [answer, setAnswer] = useState<AskAnswer | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    const q = question.trim()
    if (q.length < 3 || busy) return
    setBusy(true)
    setError(null)
    try {
      setAnswer(
        await api<AskAnswer>(`/public/${encodeURIComponent(shareId)}/ask`, {
          method: 'POST',
          body: { question: q },
          auth: false,
        }),
      )
    } catch (err) {
      setAnswer(null)
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const byId = new Map(answer?.sources.map((s) => [s.id, s]))

  return (
    <Tile className="mb-4">
      <form onSubmit={submit}>
        <label htmlFor="ask" className="mb-2 flex items-center gap-1.5 text-xs text-muted">
          <Sparkles size={16} aria-hidden="true" />
          Hỏi về hồ sơ này
        </label>
        <div className="flex gap-2">
          <Input
            id="ask"
            value={question}
            maxLength={MAX}
            placeholder="Ví dụ: Có kinh nghiệm xuất khẩu không?"
            onChange={(e) => setQuestion(e.target.value)}
          />
          <Button small type="submit" disabled={busy || question.trim().length < 3}>
            {busy ? 'Đang hỏi…' : 'Hỏi'}
          </Button>
        </div>
      </form>

      <div aria-live="polite">
        {error && <p className="mt-3 text-sm text-danger">{error}</p>}

        {answer && (
          <div className="mt-3 space-y-3">
            {answer.message && <p className="text-sm text-muted">{answer.message}</p>}

            {answer.points.map((p, i) => (
              <div key={i}>
                <p className="text-[15px]">{p.text}</p>
                <Attribution tier={p.tier} by={p.verified_by} />
                <p className="mt-0.5 text-xs text-muted">Nguồn: {LABELS[byId.get(p.source_id)?.key ?? 'bio']}</p>
              </div>
            ))}

            {answer.mode !== 'llm' &&
              answer.sources.map((s) => (
                <div key={s.id} className="rounded-xl bg-surface-2 p-3">
                  <span className="text-xs text-muted">{LABELS[s.key]}</span>
                  <p className="mt-0.5 whitespace-pre-line break-words text-[15px]">{s.value}</p>
                  <Attribution tier={s.tier} by={s.verified_by} />
                </div>
              ))}

            <p className="text-xs text-muted">
              {answer.mode === 'llm'
                ? 'Trả lời do AI tạo từ nội dung công khai của hồ sơ. Hãy xem mức tin cậy ở từng ý.'
                : 'Nội dung nguyên văn từ hồ sơ công khai.'}
            </p>
          </div>
        )}
      </div>
    </Tile>
  )
}
