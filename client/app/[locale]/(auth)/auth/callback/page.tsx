import { OAuthCallbackClient } from "@/components/auth/oauth-callback-client"
import { getPageMetadata } from "@/lib/page-metadata"

export async function generateMetadata() {
  return getPageMetadata("oauthCallback")
}

export default function OAuthCallbackPage() {
  return <OAuthCallbackClient />
}
