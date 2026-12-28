import type { components } from "@/lib/api/schema"

type AllVoicesDTO = components["schemas"]["VoiceResponse"]

export interface AllVoice {
  id: string
  name: string
  description: string
  category: AllVoicesDTO["category"]
  language: string
  variant: AllVoicesDTO["variant"]
  audioUrl: string
  avatarUrl: string | null
}

export function mapAllVoice(dto: AllVoicesDTO): AllVoice {
  return {
    id: dto.id,
    name: dto.name,
    description: dto.description,
    category: dto.category,
    language: dto.language,
    variant: dto.variant,
    audioUrl: dto.audio_url,
    avatarUrl: dto.avatar_url,
  }
}
