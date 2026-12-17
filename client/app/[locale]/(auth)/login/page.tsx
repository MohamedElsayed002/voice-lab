
import { LoginForm } from "@/components/auth/login-form"
import { getPageMetadata } from "@/lib/page-metadata"

export async function generateMetadata() {
  return getPageMetadata("login")
}

export default async function LoginPage() {

  return (
    <main className="flex min-h-screen w-full items-center justify-center px-5 py-6 sm:px-8 lg:h-svh lg:min-h-0 lg:py-4">
      <LoginForm  />
    </main>
  )
}
