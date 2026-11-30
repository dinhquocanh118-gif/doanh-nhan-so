import { useState, type FormEvent } from 'react'
import { Navigate } from 'react-router-dom'
import { errorMessage } from '../api'
import { useAuth } from '../auth'
import { useToast } from '../toast'
import { Button, Input } from '../ui'

export function LoginPage() {
  const { token, signIn } = useAuth()
  const toast = useToast()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)

  if (token) return <Navigate to="/" replace />
  const register = mode === 'register'

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    try {
      await signIn(mode, username.trim(), password)
    } catch (err) {
      toast(errorMessage(err), 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-sm flex-col justify-center px-5 py-10">
      <p className="text-sm text-muted">Danhfolio</p>
      <h1 className="mb-1 mt-1 text-3xl">{register ? 'Tạo tài khoản' : 'Đăng nhập'}</h1>
      <p className="mb-6 text-sm text-muted">Hồ sơ doanh nhân có xác nhận từ tổ chức của bạn.</p>
      <form onSubmit={submit} className="space-y-4">
        <div>
          <label htmlFor="username" className="mb-1.5 block text-sm text-muted">
            Tên đăng nhập
          </label>
          <Input
            id="username"
            required
            autoComplete="username"
            autoCapitalize="none"
            pattern="[A-Za-z0-9._\-]{3,32}"
            title="3 đến 32 ký tự: chữ không dấu, số, . _ -"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
          {register && <p className="mt-1.5 text-xs text-muted">3 đến 32 ký tự: chữ không dấu, số, . _ -</p>}
        </div>
        <div>
          <label htmlFor="password" className="mb-1.5 block text-sm text-muted">
            Mật khẩu
          </label>
          <Input
            id="password"
            type="password"
            required
            minLength={register ? 8 : 1}
            autoComplete={register ? 'new-password' : 'current-password'}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {register && <p className="mt-1.5 text-xs text-muted">Ít nhất 8 ký tự.</p>}
        </div>
        <Button type="submit" disabled={busy} className="w-full">
          {register ? 'Tạo tài khoản' : 'Đăng nhập'}
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted">
        {register ? 'Đã có tài khoản? ' : 'Chưa có tài khoản? '}
        <button
          type="button"
          className="text-brand underline-offset-2 hover:underline"
          onClick={() => setMode(register ? 'login' : 'register')}
        >
          {register ? 'Đăng nhập' : 'Tạo tài khoản'}
        </button>
      </p>
    </div>
  )
}
