import { Settings } from "@/components/settings";
import { getPageMetadata } from "@/lib/page-metadata";

export async function generateMetadata() {
    return getPageMetadata("settings");
}

type PageProps = {
    searchParams: Promise<{ tab?: string | string[] }>;
};

export default async function Page({ searchParams }: PageProps) {

    const { tab } = await searchParams
    const initialTab = tab === "credentials" ? "credentials" : "settings"
    return (
        <Settings key={initialTab} initialTab={initialTab} />
    )
}
