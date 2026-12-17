
import { RegisterForm } from "@/components/auth/register-form"
import { getPageMetadata } from "@/lib/page-metadata"

export async function generateMetadata() {
  return getPageMetadata("register")
}

export default function RegisterPage() {
  return (
    <main className="flex min-h-svh w-full items-center justify-center px-5 py-8 sm:px-8">
      <RegisterForm />
    </main>
  )
}
