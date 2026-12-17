import { ArrowRight, Sparkles } from "lucide-react"
import { getTranslations } from "next-intl/server"
import { Link } from "@/i18n/navigation"

export async function FAQCTA() {
  const t = await getTranslations("FAQCTA")

  return (
    <section className="bg-[#09090b] px-5 pb-16 pt-2 text-white sm:px-8 sm:pb-24">
      <div className="relative mx-auto flex max-w-5xl flex-col items-center overflow-hidden rounded-2xl border border-violet-500/20 bg-[radial-gradient(ellipse_at_50%_0%,rgba(139,92,246,0.18),transparent_58%),linear-gradient(110deg,#141316,#24212b_52%,#141316)] px-6 py-12 text-center shadow-[0_0_35px_rgba(124,58,237,0.12)] sm:px-12 sm:py-16">
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 bg-gradient-to-b from-white/[0.03] to-transparent" />
        <div className="relative">
          <span className="mb-5 inline-flex items-center gap-1.5 rounded-full border border-violet-300/10 bg-violet-300/10 px-3 py-1 text-[10px] font-medium text-violet-200">
            {t("badge")}
          </span>
          <h2 className="mx-auto max-w-2xl text-3xl font-semibold leading-tight tracking-tight sm:text-4xl">
            {t("titleLineOne")} <span className="text-primary">{t("titleHighlight")}</span>
          </h2>
          <p className="mx-auto mt-4 max-w-xl text-sm leading-relaxed text-zinc-400">
            {t("description")}
          </p>
          <Link href="/register" className="mt-7 inline-flex items-center gap-2 rounded-lg bg-primary px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-violet-950/30 transition hover:brightness-110 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-300 focus-visible:ring-offset-2 focus-visible:ring-offset-[#17151c]">
            {t("button")}
            <ArrowRight aria-hidden="true" className="size-4 rtl:rotate-180" />
          </Link>
          <p className="mt-5 text-[10px] text-zinc-500">{t("note")}</p>
        </div>
      </div>
    </section>
  )
}
