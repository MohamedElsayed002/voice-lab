import { VerifyOTP } from "@/components/auth/verify-otp";
import { getPageMetadata } from "@/lib/page-metadata";

export async function generateMetadata() {
    return getPageMetadata("verifyOtp");
}

export default function Page() {
    return (
        <VerifyOTP/>
    )
}