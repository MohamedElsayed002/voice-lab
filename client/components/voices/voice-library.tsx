"use client"

import { useMemo, useState } from "react"
import { AudioLines, Mic2, Sparkles } from "lucide-react"
import { Link } from "@/i18n/navigation"
import type { components } from "@/lib/api/schema"
import { useVoiceLibraryParams, useVoices } from "@/hooks/use-voices"
import { FeaturedVoice } from "./featured-voice"
import { VoiceCard } from "./voice-card"
import { VoiceFilters } from "./voice-filters"
import { Skeleton } from "../ui/skeleton"

type Voice = components["schemas"]["VoiceResponse"]
const EMPTY_VOICES: Voice[] = []

export function VoiceLibrary() {

  const voicesQuery = useVoices()
  const { params, setSearch, setType, setCategory, setSelectedVoice } = useVoiceLibraryParams()
  const [activeVoiceId, setActiveVoiceId] = useState<string | null>(null)
  const voices = voicesQuery.data ?? EMPTY_VOICES

  const categories = useMemo(
    () => [...new Set(voices.map((voice) => voice.category))].sort(),
    [voices],
  )

  const counts = useMemo(() => ({
    all: voices.length,
    system: voices.filter((voice) => voice.variant === "system").length,
    custom: voices.filter((voice) => voice.variant === "custom").length,
  }), [voices])
  
  const filteredVoices = useMemo(() => {
    const query = params.q.trim().toLocaleLowerCase()
    return voices.filter((voice) => {
      const matchesTab = params.type === "all" || voice.variant === params.type
      const matchesCategory = !params.category || voice.category === params.category
      const searchableText = `${voice.name} ${voice.description} ${voice.language} ${voice.category}`.toLocaleLowerCase()
      return matchesTab && matchesCategory && (!query || searchableText.includes(query))
    })
  }, [params.category, params.q, params.type, voices])

  const featuredVoice = voices.find((voice) => voice.id === params.voice) ?? voices[0]
  const targetVoiceId = activeVoiceId ?? featuredVoice?.id
  const visibleVoices = featuredVoice
    ? filteredVoices.filter((voice) => voice.id !== featuredVoice.id)
    : filteredVoices

  function togglePlayback(voiceId: string) {
    setActiveVoiceId((current) => current === voiceId ? null : voiceId)
  }

  function toggleSelection(voice: Voice) {
    void setSelectedVoice(params.voice === voice.id ? null : voice.id)
  }

  return (
    <div className="min-h-full">
      <main className="mx-auto w-full max-w-[1500px] px-4 py-6 sm:px-6 sm:py-8 xl:px-8">
        <header className="mb-5 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <div className="mb-2 flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-primary">
              Your voice collection
            </div>
            <h1 className="text-2xl font-semibold tracking-tight sm:text-[30px]">Voice Lab</h1>
            <p className="mt-1 max-w-2xl text-xs leading-5 text-muted-foreground sm:text-sm">
              Explore your AI voices, preview their sound, and choose the right voice for your next project.
            </p>
          </div>
          <div className="flex items-center gap-2 self-start sm:self-auto">
            <div className="flex h-9 items-center gap-2 rounded-lg border border-border bg-card px-3 text-xs text-muted-foreground">
              <AudioLines className="size-3.5 text-primary" />
              <span><strong className="text-card-foreground">{voices.length}</strong> voices</span>
            </div>
            {targetVoiceId && (
              <Link
                href={`/text-to-speech?voiceId=${encodeURIComponent(targetVoiceId)}`}
                className="inline-flex h-9 items-center gap-2 rounded-lg bg-primary px-3 text-xs font-semibold text-primary-foreground transition hover:bg-primary/90"
              >
                <Mic2 className="size-3.5" /> Generate speech with this voice
              </Link>
            )}
          </div>
        </header>

        {featuredVoice && (
          <FeaturedVoice
            voice={featuredVoice}
            selected={Boolean(params.voice)}
            active={activeVoiceId === featuredVoice.id}
            onToggle={() => togglePlayback(featuredVoice.id)}
          />
        )}

        <VoiceFilters
          search={params.q}
          onSearch={(q) => void setSearch(q)}
          tab={params.type}
          onTab={(type) => void setType(type)}
          counts={counts}
          categories={categories}
          category={params.category}
          onCategory={(category) => void setCategory(category)}
        />

        {voicesQuery.isPending ? (
          <section aria-busy="true" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
            {Array.from({ length: 8 }, (_, index) => (
            <Skeleton key={index} className="h-[220px] animate-pulse rounded-xl border border-border bg-card" />
            ))}
          </section>
        ) : voicesQuery.isError ? (
          <section className="rounded-xl border border-destructive/30 bg-destructive/5 p-6 text-sm text-foreground">
            Couldn’t load the voice library. Check that the voice service is running, then refresh this page.
          </section>
        ) : filteredVoices.length === 0 ? (
          <section className="flex min-h-56 flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card/50 px-6 text-center">
            <span className="mb-3 grid size-11 place-items-center rounded-xl bg-primary/10 text-primary"><AudioLines className="size-5" /></span>
            <h2 className="text-sm font-semibold text-foreground">{voices.length ? "No matching voices" : "Your voice library is ready"}</h2>
            <p className="mt-1 max-w-sm text-xs leading-5 text-muted-foreground">
              {voices.length ? "Try another search or clear a filter." : "Voices from your service will appear here with playable waveform previews."}
            </p>
          </section>
        ) : visibleVoices.length === 0 ? (
          <section className="rounded-xl border border-border bg-card p-6 text-center text-xs text-muted-foreground">
            This voice is shown in the preview above.
          </section>
        ) : (
          <>
            <div className="mb-3 flex items-center justify-between px-0.5">
              <h2 className="text-xs font-semibold text-foreground">Browse voices <span className="ml-1.5 font-normal text-muted-foreground">{visibleVoices.length}</span></h2>
              {params.voice && <button type="button" onClick={() => void setSelectedVoice(null)} className="text-[10px] text-primary hover:text-primary/80">Clear selection</button>}
            </div>
            <section aria-label="Available voices" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
              {visibleVoices.map((voice) => (
                <VoiceCard
                  key={voice.id}
                  voice={voice}
                  active={activeVoiceId === voice.id}
                  onToggle={() => togglePlayback(voice.id)}
                  selected={params.voice === voice.id}
                  onSelect={() => toggleSelection(voice)}
                />
              ))}
            </section>
          </>
        )}
      </main>
    </div>
  )
}
