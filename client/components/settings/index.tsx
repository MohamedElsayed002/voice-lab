"use client"

import { useTranslations } from "next-intl"
import { UserData } from "./user-data"


import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Credentials } from "./credentials"
import { useEffect, useState } from "react"
import { Input } from "../ui/input"


type SettingsActiveTab = {
    initialTab: "settings" | "credentials"
}

export const Settings = ({ initialTab }: SettingsActiveTab) => {
    const [activeTab, setActiveTab] = useState(initialTab)
    const t = useTranslations("settings")

    useEffect(() => {
        const url = new URL(window.location.href)
        if (url.searchParams.get("tab") !== activeTab) {
            url.searchParams.set("tab", activeTab)
            window.history.replaceState(null, "", `${url.pathname}${url.search}${url.hash}`)
        }
    }, [activeTab])

    return (
        <div className="flex min-h-0 flex-1 flex-col p-8 md:p-20">
            <h1 className="text-2xl font-semibold tracking-tight">{t("header")}</h1>
            <p className="mt-1 text-sm text-muted-foreground">{t("description")}</p>
            <Tabs value={activeTab} onValueChange={(value) => {
                if (value === "settings" || value === "credentials") {
                    setActiveTab(value)
                }
            }}
                className="mt-8 gap-6">
                <TabsList variant="line" style={{ height: "auto" }} className="-mt-2 w-fit justify-start gap-6 rounded-none border-0 border-b border-border bg-transparent p-0">
                    <TabsTrigger
                        value="settings"
                        className="h-9 flex-none rounded-none border-0 px-4 text-xs text-muted-foreground after:bottom-[8px] after:z-10 after:h-0.5 after:bg-primary data-active:text-foreground data-active:after:opacity-100"
                    >
                        Settings
                    </TabsTrigger>
                    <TabsTrigger
                        value="credentials"
                        className="h-9 flex-none rounded-none border-0 px-4 text-xs text-muted-foreground after:bottom-[8px] after:z-10 after:h-0.5 after:bg-primary data-active:text-foreground data-active:after:opacity-100"
                    >
                        Credentials
                    </TabsTrigger>
                </TabsList>
                <TabsContent value="settings" className="mt-0 focus-visible:outline-none">
                    <UserData />
                </TabsContent>
                <TabsContent value="credentials" className="mt-0 focus-visible:outline-none">
                    <Credentials />
                </TabsContent>
            </Tabs>
            {/* <input type="text" inputMode="numeric" pattern="\d*" /> */}
            {/* <Input type="text" inputMode="numeric" pattern=""/> */}
        </div>
    )
}
