import { ForgotPasswordForm } from "@/components/auth/forgot-password-form"
import type { Metadata } from 'next'
import { getPageMetadata } from "@/lib/page-metadata"

export async function generateMetadata(): Promise<Metadata> {
  return getPageMetadata("forgotPassword")
}


export default function ForgotPasswordPage() {
  return (
    <main className="flex min-h-svh w-full items-center justify-center px-5 py-8 sm:px-8">
      <ForgotPasswordForm />
    </main>
  )
}
