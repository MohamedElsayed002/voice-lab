import { Voices } from "@/components/voices"
import { getPageMetadata } from "@/lib/page-metadata"

export async function generateMetadata() {
  return getPageMetadata("voices")
}

export default  function VoicesPage() {
  return <Voices/>
}
