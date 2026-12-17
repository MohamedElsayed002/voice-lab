

import { getPageMetadata } from "@/lib/page-metadata";

export async function generateMetadata() {
    return getPageMetadata("podcastDebate");
}


export default function GeneratePodcastDebarPage() {
    return (
        <div className="min-h-screen grid place-items-center">
            <h1 className="text-7xl font-bold">Generate Podcast Debate</h1>
        </div>
    )
}
