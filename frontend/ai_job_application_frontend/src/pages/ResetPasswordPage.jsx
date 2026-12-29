import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useLocation, useNavigate } from 'react-router'
import { toast } from 'sonner'

import { useAuth } from '@/auth/useAuth'
import { FormError } from '@/components/common/FormError'
import { FormField } from '@/components/common/FormField'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { authApi } from '@/features/auth/api'
import { PASSWORD_MIN_LENGTH, resetPasswordSchema } from '@/features/auth/schemas'
import { applyServerErrors } from '@/lib/forms'

/** Opened from the emailed link: /reset-password#token=… (the part after # stays in the browser). */
export default function ResetPasswordPage() {
  const { status, logout } = useAuth()
  const navigate = useNavigate()
  const token = new URLSearchParams(useLocation().hash.slice(1)).get('token')
  const [rejected, setRejected] = useState(false)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(resetPasswordSchema),
    defaultValues: { new_password: '', confirm_password: '' },
  })

  const onSubmit = async ({ new_password }) => {
    try {
      await authApi.resetPassword({ token, new_password })
    } catch (error) {
      if (error?.code === 'INVALID_RESET_TOKEN') {
        setRejected(true)
        return
      }
      if (error?.code === 'WEAK_PASSWORD') {
        setError('new_password', { type: 'server', message: error.message })
        return
      }
      applyServerErrors(error, setError, ['new_password'])
      return
    }
    // The server ended every session, so a browser that was still signed in must forget its own.
    if (status === 'authenticated') await logout().catch(() => {})
    toast.success('Password changed. Please sign in with the new one.')
    navigate('/login', { replace: true })
  }

  if (!token || rejected) {
    return (
      <Card>
        <CardHeader role="alert">
          <CardTitle className="text-xl">This link does not work</CardTitle>
          <CardDescription>
            It has expired, was already used, or is incomplete. Ask for a new one.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link to="/forgot-password" className="text-sm font-medium text-primary hover:underline">
            Get a new link
          </Link>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-xl">Choose a new password</CardTitle>
        <CardDescription>This signs you out on all devices.</CardDescription>
      </CardHeader>
      <CardContent>
        <form className="flex flex-col gap-4" onSubmit={handleSubmit(onSubmit)} noValidate>
          <FormError message={errors.root?.server?.message} />
          <FormField
            label="New password"
            type="password"
            autoComplete="new-password"
            hint={`At least ${PASSWORD_MIN_LENGTH} characters.`}
            registration={register('new_password')}
            error={errors.new_password}
          />
          <FormField
            label="Confirm new password"
            type="password"
            autoComplete="new-password"
            registration={register('confirm_password')}
            error={errors.confirm_password}
          />
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Saving…' : 'Save new password'}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}
