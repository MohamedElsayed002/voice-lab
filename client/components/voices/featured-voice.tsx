import { Activity, AudioLines } from "lucide-react"
import type { components } from "@/lib/api/schema"
import { AudioPreview } from "./audio-preview"
import { VoiceAvatar } from "./voice-avatar"

type Voice = components["schemas"]["VoiceResponse"]

export function FeaturedVoice({
  voice,
  selected,
  active,
  onToggle,
}: {
  voice: Voice
  selected: boolean
  active: boolean
  onToggle: () => void
}) {
  const apiBaseUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
  const audioUrl = new URL(`/voices/${encodeURIComponent(voice.id)}/audio`, apiBaseUrl).toString()

  return (
    <section className="relative mb-5 overflow-hidden rounded-xl border border-primary/20 bg-gradient-to-br from-card via-background to-muted p-4 shadow-sm sm:p-5">
      <div className="pointer-events-none absolute -right-10 -top-20 size-56 rounded-full bg-primary/10 blur-3xl" />
      <div className="relative flex flex-col gap-4 sm:flex-row sm:items-center">
        <div className="relative shrink-0 p-[2px]">
          {/* <VoiceOrb seed={voice.id} size={48} /> */}
          {
            voice.avatar_url ? (
              <img src={voice.avatar_url} alt={voice.name} className="w-[50px] h-[50px]" />
            ) : (
              <VoiceAvatar seed={voice.id} name={voice.name} className="size-10" />
            )
          }
          <span className="absolute -bottom-1 -right-1 grid size-5 place-items-center rounded-full border-2 border-card bg-emerald-400 text-emerald-950">
            <Activity className="size-2.5" />
          </span>
        </div>
        <div className="min-w-0 flex-1">
          <div className="mb-1 flex flex-wrap items-center gap-2">
            {/* <Sparkles className="size-3.5 text-primary" /> */}
            <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-primary">{selected ? "Selected voice" : "Featured voice"}</span>
            {active && <span className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-[9px] font-medium text-emerald-700 dark:text-emerald-300">Now playing</span>}
          </div>
          <div className="flex min-w-0 items-baseline gap-2">
            <h2 className="truncate text-base font-semibold text-card-foreground">{voice.name}</h2>
            <span className="shrink-0 text-[10px] text-muted-foreground">{voice.language} · {voice.category.replaceAll("_", " ")}</span>
          </div>
          <p className="mt-1 truncate text-xs text-muted-foreground">{voice.description || "A featured pick from your voice collection."}</p>
        </div>
        <div className="w-full sm:max-w-[330px]">
          <div className="mb-1.5 flex items-center gap-1.5 text-[9px] font-medium uppercase tracking-wider text-muted-foreground"><AudioLines className="size-3" /> Listen to a sample</div>
          <AudioPreview
            voiceId={voice.id}
            voiceName={voice.name}
            audioUrl={audioUrl}
            active={active}
            onToggle={onToggle}
            featured
          />
        </div>
      </div>
    </section>
  )
}
