import { getTranslations } from "next-intl/server"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"

const questions = ["ownVoice", "generationTime", "conversation", "ownership", "languages", "editScript"] as const

export async function AccordionDemo() {
  const t = await getTranslations("FAQ")

  return (
    <section id="faq" className="relative isolate overflow-hidden bg-[#09090b] px-6 py-20 text-white sm:py-24">
      <div className="mx-auto max-w-3xl">
        <div className="mb-8 border-t border-white/10" />
        <header className="mb-8 text-center">
          <p className="mb-2 text-[10px] font-semibold uppercase tracking-wide text-violet-400">{t("eyebrow")}</p>
          <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">{t("title")}</h2>
          <p className="mt-2 text-sm text-zinc-400">{t("description")}</p>
        </header>
        <Accordion defaultValue={["editScript"]} className="gap-1.5">
          {questions.map((question) => (
            <AccordionItem key={question} value={question} className="rounded-lg border border-white/[0.04] bg-[#171719] px-3">
              <AccordionTrigger className="py-3 text-xs font-semibold text-zinc-100 hover:no-underline">
                {t(`questions.${question}.title`)}
              </AccordionTrigger>
              <AccordionContent className="text-xs leading-relaxed text-zinc-400">
                {t(`questions.${question}.answer`)}
              </AccordionContent>
            </AccordionItem>
          ))}
        </Accordion>
      </div>
    </section>
  )
}
