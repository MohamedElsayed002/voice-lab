import type { Metadata } from "next"
import { getTranslations } from "next-intl/server"

export type PageMetadataKey =
  | "onboard"
  | "oauthCallback"
  | "forgotPassword"
  | "login"
  | "register"
  | "resetPassword"
  | "verifyOtp"
  | "podcastDebate"
  | "myVoices"
  | "voiceDetail"
  | "settings"
  | "studio"
  | "textToSpeech"
  | "voices"

export async function getPageMetadata(page: PageMetadataKey): Promise<Metadata> {
  const t = await getTranslations(`PageMetadata.${page}`)
  return { title: t("title"), description: t("description") }
}
