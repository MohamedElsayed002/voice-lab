import { SingleVoice } from "@/components/single-voice"
import { getPageMetadata } from "@/lib/page-metadata"

export async function generateMetadata() {
    return getPageMetadata("voiceDetail")
}

export default async function Page({
    params,
}: {
    params: Promise<{ locale: string; voiceId: string }>
}) {
    const { voiceId } = await params

    return (
        <SingleVoice voiceId={voiceId} />
    )
}
