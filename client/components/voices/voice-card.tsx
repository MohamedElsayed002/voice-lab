"use client"

import { useState } from "react"
import { Check, Star } from "lucide-react"
import type { components } from "@/lib/api/schema"
import { VoiceOrb } from "@/components/shared/voice-orb"
import { AudioPreview } from "./audio-preview"
import { VoiceAvatar } from "./voice-avatar"
import Image from "next/image"

type Voice = components["schemas"]["VoiceResponse"]

export function VoiceCard({
  voice,
  active,
  onToggle,
  selected,
  onSelect,
}: {
  voice: Voice
  active: boolean
  onToggle: () => void
  selected: boolean
  onSelect: () => void
}) {
  const [favorite, setFavorite] = useState(false)

  return (
    <article className={`flex min-h-[220px] flex-col rounded-xl border p-4 shadow-sm transition-colors ${selected ? "border-primary/50 bg-primary/5" : "border-border bg-card hover:border-primary/30 hover:shadow-md"}`}>
      <div className="flex min-w-0 items-start gap-3">
        <div className="bg-gradient-to-br from-violet-500/20 to-cyan-400/10 p-0.5">
          {
            voice.avatar_url ? <img className="w-[50px] h-[50px] " src={voice.avatar_url} alt={voice.name}  /> : (
              <VoiceAvatar seed={voice.id} name={voice.name} className="size-10 rounded-full" />

            )
          }
          {/* <VoiceOrb seed={voice.id} size={40} /> */}
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h2 className="truncate text-sm font-semibold text-card-foreground">{voice.name}</h2>
            <span className="rounded bg-primary/10 px-1.5 py-0.5 text-[9px] font-medium capitalize text-primary">{voice.variant}</span>
          </div>
          <p className="mt-1 line-clamp-2 min-h-8 text-[11px] leading-4 text-muted-foreground">
            {voice.description || "A distinctive voice for your next project."}
          </p>
        </div>
        <button
          type="button"
          aria-label={favorite ? `Remove ${voice.name} from favorites` : `Add ${voice.name} to favorites`}
          aria-pressed={favorite}
          onClick={() => setFavorite((value) => !value)}
          className={`rounded-md p-1 transition hover:bg-accent ${favorite ? "text-amber-500" : "text-muted-foreground hover:text-foreground"}`}
        >
          <Star className="size-3.5" fill={favorite ? "currentColor" : "none"} />
        </button>
      </div>

      <div className="mt-3 flex flex-wrap gap-1.5">
        <span className="rounded-full border border-border bg-muted px-2 py-1 text-[10px] capitalize text-muted-foreground">{voice.category.replaceAll("_", " ")}</span>
        <span className="rounded-full border border-border bg-muted px-2 py-1 text-[10px] text-muted-foreground">{voice.language}</span>
      </div>

      <div className="mt-auto pt-4">
        <div className="mb-2 text-[9px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">Voice sample</div>
        <AudioPreview
          voiceId={voice.id}
          voiceName={voice.name}
          audioUrl={audioUrlFor(voice.id)}
          active={active}
          onToggle={onToggle}
        />
        <div className="mt-3 flex items-center justify-between border-t border-border pt-3">
          <span className="text-[10px] text-muted-foreground">{voice.variant === "system" ? "Voice Lab collection" : "Your custom voice"}</span>
          <button
            type="button"
            aria-pressed={selected}
            onClick={onSelect}
            className={`inline-flex h-7 items-center gap-1 rounded-md px-2.5 text-[10px] font-semibold transition ${selected ? "bg-primary/10 text-primary" : "bg-primary text-primary-foreground hover:bg-primary/90"}`}
          >
            {selected ? <><Check className="size-3" /> Selected</> : "Select voice"}
          </button>
        </div>
      </div>
    </article>
  )
}

function audioUrlFor(voiceId: string) {
  const baseUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
  return new URL(`/voices/${encodeURIComponent(voiceId)}/audio`, baseUrl).toString()
}
