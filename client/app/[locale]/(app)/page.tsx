import { HeroSection } from "@/components/home/hero-section";
import { Process } from "@/components/home/process";
import { FeatureShowcase } from "@/components/home/feature-showcase";
import { AudioPreview } from "@/components/home/audio-preview";
import { TrustedCompanies } from "@/components/home/trusted";
import { Header } from "@/components/shared/header";
import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { AccordionDemo } from "@/components/home/faq";
import { FAQCTA } from "@/components/home/faq-cta";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Home.metadata");

  return {
    title: t("title"),
    description: t("description"),
  };
}

export default function App() {
  return (
    <main>
      <Header />
      <div className="relative isolate flex min-h-[calc(100svh-4rem)] flex-col overflow-hidden">
        <iframe
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 z-0 h-full w-full border-0"
          loading="eager"
          src="/shader.html"
          title="Animated studio background"
          tabIndex={-1}
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 z-[1] bg-background/20"
        />
        <HeroSection />
      </div>
      <TrustedCompanies />
      <Process />
      <FeatureShowcase />
      <AudioPreview />
      <AccordionDemo/>
      <FAQCTA />
    </main>
  );
}
