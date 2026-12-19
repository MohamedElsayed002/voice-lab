import Link from "next/link"
import { ArrowUpRight, UserRound } from "lucide-react"

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import type { Voice } from "./types"

function formatLabel(value: string) {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
}

export default function VoiceProfileHeader({ voice }: { voice: Voice }) {
  return (
    <section className="relative overflow-hidden rounded-2xl border border-border bg-card p-5 shadow-sm md:p-7">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_90%_10%,rgba(249,115,22,0.12),transparent_42%),radial-gradient(ellipse_at_15%_100%,rgba(45,212,191,0.08),transparent_38%)]"
      />
      <div className="relative flex flex-col gap-6 md:flex-row md:items-center">
        <Avatar className="size-24 shrink-0 rounded-2xl border border-primary/20 bg-muted shadow-sm">
          <AvatarImage alt={`${voice.name} avatar`} src={voice.avatar_url ?? undefined} />
          <AvatarFallback className="rounded-2xl bg-primary/10 text-primary">
            {voice.name ? (
              voice.name.slice(0, 2).toUpperCase()
            ) : (
              <UserRound aria-hidden="true" className="size-8" />
            )}
          </AvatarFallback>
        </Avatar>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight text-card-foreground md:text-3xl">
              {voice.name}
            </h1>
            <span className="rounded-full border border-primary/20 bg-primary/10 px-2.5 py-1 text-[11px] font-medium text-primary">
              {formatLabel(voice.variant)} Voice
            </span>
          </div>

          <div className="mt-3 flex flex-wrap gap-2">
            <span className="rounded-md bg-primary/10 px-2.5 py-1 text-xs text-primary">
              {formatLabel(voice.category)}
            </span>
            <span className="rounded-md bg-muted px-2.5 py-1 text-xs text-muted-foreground">
              {voice.language.toUpperCase()}
            </span>
            <span className="rounded-md bg-muted px-2.5 py-1 text-xs capitalize text-muted-foreground">
              {voice.status}
            </span>
          </div>

          <p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground">
            {voice.description || "No description has been added for this voice."}
          </p>
        </div>

        <div className="flex shrink-0 flex-wrap gap-2 md:flex-col">
          <Button
            className="bg-primary text-primary-foreground hover:bg-primary/90"
            render={<Link href="#voice-sample" />}
          >
            Preview sample
          </Button>
          <Button
            className="border-border bg-background text-foreground hover:bg-accent hover:text-accent-foreground"
            render={<Link href="#voice-information" />}
            variant="outline"
          >
            Edit details
            <ArrowUpRight aria-hidden="true" className="size-4" />
          </Button>
        </div>
      </div>
    </section>
  )
}
