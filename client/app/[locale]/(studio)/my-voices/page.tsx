import { MyVoices } from "@/components/my-voices";
import { getPageMetadata } from "@/lib/page-metadata";

export async function generateMetadata() {
    return getPageMetadata("myVoices");
}


export default function Page() {
    return (
        <MyVoices/>
    )
}
