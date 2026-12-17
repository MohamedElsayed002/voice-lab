

import { getPageMetadata } from "@/lib/page-metadata"

export async function generateMetadata() {
    return getPageMetadata("onboard")
}

export default function Page() {
    return (
        <div>
            On board page
        </div>
    )
}
