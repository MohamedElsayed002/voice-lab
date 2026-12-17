import type { ReactNode } from "react";
import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { AppFooter } from "@/components/shared/footer";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("SiteMetadata");
  return { title: t("appTitle"), description: t("appDescription") };
}

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <>
      {children}
      <AppFooter />
    </>
  );
}
