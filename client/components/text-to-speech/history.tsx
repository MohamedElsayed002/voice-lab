"use client"

import { useLocale, useTranslations } from "next-intl"
import { useGetUserHistory } from "@/hooks/use-voices"

export const History = () => {
  const t = useTranslations("TextToSpeech")
  const locale = useLocale()
  const { data, isLoading, error } = useGetUserHistory()
  const dateFormatter = new Intl.DateTimeFormat(locale, {
    dateStyle: "medium",
    timeStyle: "short",
  })
  const formatDate = (value: string) => {
    const date = new Date(value)
    return Number.isNaN(date.getTime()) ? value : dateFormatter.format(date)
  }

  return (
    <div className="space-y-3">
      <h2 className="text-sm font-semibold">{t("historyTitle")}</h2>
      {isLoading && <p className="text-sm text-muted-foreground">{t("loadingHistory")}</p>}
      {error && (
        <p className="text-sm text-destructive" role="alert">
          {t("historyError")}
        </p>
      )}
      {!isLoading && !error && data?.length === 0 && (
        <p className="text-sm text-muted-foreground">{t("emptyHistory")}</p>
      )}
      {data && data.length > 0 && (
        <ul className="space-y-3">
          {data.map((item) => (
            <li
              key={item.id}
              className="group space-y-3 rounded-xl border bg-card p-4 shadow-sm transition-colors hover:border-primary/30"
            >
              <div className="space-y-2">
                <div className="flex min-w-0 items-start justify-between gap-3">
                  <p className="min-w-0 truncate text-sm font-semibold" title={item.voice_name}>
                    {item.voice_name}
                  </p>
                  <span className="shrink-0 rounded-full bg-muted px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                    {item.provider}
                  </span>
                </div>
                <time
                  className="block text-xs text-muted-foreground"
                  dateTime={item.created_at}
                >
                  {t("createdAt", { date: formatDate(item.created_at) })}
                </time>
                <time
                  className="block text-xs text-muted-foreground"
                  dateTime={item.last_activity}
                >
                  {t("lastActivity", { date: formatDate(item.last_activity) })}
                </time>
                <p className="line-clamp-3 whitespace-pre-wrap break-words text-xs leading-relaxed text-muted-foreground">
                  {item.text}
                </p>
              </div>
              {item.audio_url && (
                <audio
                  className="h-9 w-full"
                  controls
                  preload="none"
                  src={item.audio_url}
                />
              )}
              {item.generation_status !== "completed" && (
                <p className="text-xs capitalize text-muted-foreground">
                  {item.generation_status}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
