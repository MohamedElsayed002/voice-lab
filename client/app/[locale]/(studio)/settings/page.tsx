import { Settings } from "@/components/settings";
import { getPageMetadata } from "@/lib/page-metadata";

export async function generateMetadata() {
    return getPageMetadata("settings");
}

export default function Page() {
    return (
      <Settings/>
    )
}
