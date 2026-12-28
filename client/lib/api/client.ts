import createClient from "openapi-fetch";
import type { paths } from './schema'
import { apiBaseUrl } from "@/lib/api/base-url"

export const api = createClient<paths>({
    baseUrl: apiBaseUrl
})
