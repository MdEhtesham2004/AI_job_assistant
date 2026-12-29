import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'

import { FormError } from '@/components/common/FormError'
import { FormField } from '@/components/common/FormField'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { authApi } from '@/features/auth/api'
import { forgotPasswordSchema } from '@/features/auth/schemas'
import { applyServerErrors } from '@/lib/forms'

export default function ForgotPasswordPage() {
  const [sentTo, setSentTo] = useState(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm({ resolver: zodResolver(forgotPasswordSchema), defaultValues: { email: '' } })

  const onSubmit = async ({ email }) => {
    try {
      await authApi.forgotPassword({ email })
      setSentTo(email)
    } catch (error) {
      applyServerErrors(error, setError, ['email'])
    }
  }

  if (sentTo) {
    return (
      <Card>
        <CardHeader role="status">
          <CardTitle className="text-xl">Check your email</CardTitle>
          {/* "If": the server never says whether an account exists. */}
          <CardDescription>
            If <strong>{sentTo}</strong> has an account, a link to choose a new password is on its
            way. It works once and expires soon. Look in your spam folder too.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <Button variant="outline" onClick={() => setSentTo(null)}>
            Use another email
          </Button>
          <BackToSignIn />
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-xl">Forgot your password?</CardTitle>
        <CardDescription>
          Enter your email and we will send you a link to choose a new one.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form className="flex flex-col gap-4" onSubmit={handleSubmit(onSubmit)} noValidate>
          <FormError message={errors.root?.server?.message} />
          <FormField
            label="Email"
            type="email"
            autoComplete="email"
            registration={register('email')}
            error={errors.email}
          />
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Sending…' : 'Send reset link'}
          </Button>
          <BackToSignIn />
        </form>
      </CardContent>
    </Card>
  )
}

function BackToSignIn() {
  return (
    <p className="text-center text-sm text-muted-foreground">
      <Link to="/login" className="font-medium text-primary hover:underline">
        Back to sign in
      </Link>
    </p>
  )
}
