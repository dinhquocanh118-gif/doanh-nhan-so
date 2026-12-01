import { ChevronDown, Sparkles } from 'lucide-react'
import { useId, useState } from 'react'
import { splitList } from '../lib'
import type { FieldKey } from '../types'

function Full({ fieldKey, value }: { fieldKey: FieldKey; value: string }) {
  if (fieldKey === 'skills') {
    return (
      <div className="mt-2 flex flex-wrap gap-1.5">
        {splitList(value).map((s) => (
          <span key={s} className="rounded-full bg-surface-2 px-3 py-1 text-[13px]">
            {s}
          </span>
        ))}
      </div>
    )
  }
  return <p className="mt-0.5 whitespace-pre-line break-words text-[15px]">{value}</p>
}

/**
 * Nội dung một trường. Có tóm tắt thì hiện tóm tắt trước, nội dung thật chỉ mở ra khi bấm "Xem chi tiết".
 * Mức tin cậy luôn áp dụng cho nội dung gốc, nên tóm tắt có nhãn riêng để không bị nhầm là lời đã được xác nhận.
 */
export function FieldValue({ fieldKey, value, summary }: { fieldKey: FieldKey; value: string; summary?: string | null }) {
  const [open, setOpen] = useState(false)
  const panel = useId()
  if (!summary) return <Full fieldKey={fieldKey} value={value} />

  return (
    <div>
      <p className="mt-0.5 break-words text-[15px]">{summary}</p>
      <p className="mt-1 inline-flex items-center gap-1 text-xs text-muted">
        <Sparkles size={14} aria-hidden="true" />
        Tóm tắt do AI
      </p>
      <div>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={panel}
          onClick={() => setOpen((o) => !o)}
          className="mt-1 inline-flex items-center gap-1 rounded-full py-1 pr-2 text-sm text-brand hover:underline"
        >
          {open ? 'Thu gọn' : 'Xem chi tiết'}
          <ChevronDown size={16} aria-hidden="true" className={`transition ${open ? 'rotate-180' : ''}`} />
        </button>
      </div>
      <div id={panel} hidden={!open} className="mt-1 border-l-2 border-line pl-3">
        <Full fieldKey={fieldKey} value={value} />
      </div>
    </div>
  )
}
