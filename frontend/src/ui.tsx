import { useLayoutEffect, useRef, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type TextareaHTMLAttributes } from 'react'

type Variant = 'primary' | 'outline' | 'ghost'

const VARIANTS: Record<Variant, string> = {
  primary: 'bg-brand text-black hover:brightness-110',
  outline: 'border border-line text-white hover:bg-white/5',
  ghost: 'text-muted hover:text-white hover:bg-white/5',
}

export function Button({
  variant = 'primary',
  small = false,
  className = '',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; small?: boolean }) {
  return (
    <button
      {...props}
      className={`inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-full font-medium transition active:scale-[0.98] disabled:opacity-50 ${
        small ? 'px-3.5 py-1.5 text-sm' : 'px-5 py-3 text-[15px]'
      } ${VARIANTS[variant]} ${className}`}
    />
  )
}

const FIELD = 'w-full rounded-xl border border-line bg-surface-2 px-3.5 py-2.5 text-[15px] text-white placeholder:text-muted/70 focus:border-brand focus:outline-none'

export function Input({ className = '', ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={`${FIELD} ${className}`} />
}

/** Ô nhiều dòng tự giãn theo nội dung. */
export function AutoTextarea({ className = '', value, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const ref = useRef<HTMLTextAreaElement>(null)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight}px`
  }, [value])
  return <textarea ref={ref} rows={2} value={value} {...props} className={`${FIELD} resize-none overflow-hidden ${className}`} />
}

export function Tile({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-2xl bg-surface p-3.5 ${className}`}>{children}</div>
}

export function Switch({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-4">
      <span className="text-[15px]">{label}</span>
      <input
        type="checkbox"
        role="switch"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="peer sr-only"
      />
      <span className="relative h-7 w-12 shrink-0 rounded-full bg-surface-2 transition peer-checked:bg-brand peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-brand after:absolute after:left-0.5 after:top-0.5 after:size-6 after:rounded-full after:bg-white after:transition peer-checked:after:translate-x-5" />
    </label>
  )
}

export function Spinner() {
  return <div className="py-16 text-center text-sm text-muted">Đang tải…</div>
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="py-16 text-center">
      <p className="text-danger">{message}</p>
      {onRetry && (
        <Button variant="outline" small className="mt-4" onClick={onRetry}>
          Thử lại
        </Button>
      )}
    </div>
  )
}

export function PageTitle({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="mb-4 mt-2">
      <h1 className="text-2xl">{title}</h1>
      {hint && <p className="mt-1 text-sm text-muted">{hint}</p>}
    </div>
  )
}
