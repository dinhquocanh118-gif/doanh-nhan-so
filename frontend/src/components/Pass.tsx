import { BadgeCheck } from 'lucide-react'
import { QRCodeSVG } from 'qrcode.react'
import { fmtDate, initials, passColor } from '../lib'

interface Props {
  name: string
  role?: string
  company?: string
  verifiedCount?: number
  updatedAt?: string | null
  /** Có giá trị thì vẽ mã QR thật ở góc thẻ. */
  qrValue?: string
  colorSeed: string
}

/** Thẻ lớn kiểu Apple Wallet ở đầu trang. */
export function Pass({ name, role, company, verifiedCount = 0, updatedAt, qrValue, colorSeed }: Props) {
  const subtitle = [role, company].filter(Boolean).join(' · ')
  return (
    <section className="rounded-3xl p-5 text-white transition-colors" style={{ background: passColor(colorSeed) }}>
      <div className="flex items-center justify-between text-xs text-white/75">
        <span>Danhfolio</span>
        <span>Hồ sơ doanh nhân</span>
      </div>
      <div className="mb-4 mt-5 flex items-center gap-4">
        <div className="grid size-[68px] shrink-0 place-items-center rounded-full bg-white/20 text-2xl" aria-hidden="true">
          {initials(name)}
        </div>
        <div className="min-w-0">
          <h1 className="break-words text-2xl leading-tight">{name || 'Chưa có tên'}</h1>
          {subtitle && <p className="mt-1 text-sm text-white/80">{subtitle}</p>}
        </div>
      </div>
      <div className="flex items-end justify-between gap-3">
        <div>
          {verifiedCount > 0 && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-brand/20 px-3 py-1 text-xs text-[#7cf0a6]">
              <BadgeCheck size={16} aria-hidden="true" />
              {verifiedCount} mục đã xác nhận
            </span>
          )}
          {updatedAt && <p className="mt-2 text-xs text-white/70">Cập nhật {fmtDate(updatedAt)}</p>}
        </div>
        {qrValue && (
          <div className="shrink-0 rounded-xl bg-white p-2">
            <QRCodeSVG value={qrValue} size={72} marginSize={0} title="Mã QR liên kết chia sẻ" />
          </div>
        )}
      </div>
    </section>
  )
}
