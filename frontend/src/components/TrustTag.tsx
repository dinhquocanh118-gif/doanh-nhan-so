import { BadgeCheck, FileText, User } from 'lucide-react'
import { TIER_LABEL } from '../lib'
import type { Tier } from '../types'

const STYLE = {
  verified: { Icon: BadgeCheck, cls: 'text-brand' },
  documented: { Icon: FileText, cls: 'text-amber' },
  self_declared: { Icon: User, cls: 'text-muted' },
} as const

/** Nhãn mức tin cậy: luôn có biểu tượng và chữ, không chỉ dựa vào màu. */
export function TrustTag({ tier }: { tier: Tier }) {
  const { Icon, cls } = STYLE[tier]
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap text-xs ${cls}`}>
      <Icon size={16} aria-hidden="true" />
      {TIER_LABEL[tier]}
    </span>
  )
}
