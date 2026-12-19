"use client"

import { useEffect, useRef, useState } from "react"
import { Link } from "@/i18n/navigation"
import { useTranslations } from "next-intl"
import { Settings, UserRound, Volume2 } from "lucide-react"

import { SignOutButton } from "@/components/auth/sign-out-button"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { SidebarMenuButton, SidebarMenuItem, useSidebar } from "@/components/ui/sidebar"
import { useAuthStore } from "@/store/auth.store"

export function SidebarAccountMenu() {
  const [menuOpen, setMenuOpen] = useState(false)
  const closeTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const pointerWithinMenu = useRef(false)
  const t = useTranslations("Sidebar")
  const tUser = useTranslations("UserDropdown")
  const user = useAuthStore((state) => state.user)
  const { open } = useSidebar()
  const displayName = user?.name?.trim() || user?.email || t("account")
  const initials = displayName.charAt(0).toUpperCase() || "A"

  function cancelClose() {
    if (closeTimer.current) clearTimeout(closeTimer.current)
    closeTimer.current = null
  }

  function scheduleClose() {
    cancelClose()
    closeTimer.current = setTimeout(() => setMenuOpen(false), 180)
  }

  useEffect(() => cancelClose, [])

  return (
    <SidebarMenuItem
      onPointerEnter={() => {
        pointerWithinMenu.current = true
        cancelClose()
        setMenuOpen(true)
      }}
      onPointerLeave={() => {
        pointerWithinMenu.current = false
        scheduleClose()
      }}
    >
      <DropdownMenu
        open={menuOpen}
        onOpenChange={(open, details) => {
          if (!open && details.reason === "trigger-press" && pointerWithinMenu.current) return
          setMenuOpen(open)
        }}
      >
        <DropdownMenuTrigger
          render={
            <SidebarMenuButton
              className="h-auto min-h-12 gap-3 px-2 py-2"
              tooltip={displayName}
            />
          }
        >
          <Avatar className="size-8 shrink-0 border border-sidebar-border">
            <AvatarImage src={user?.avatar || undefined} alt={displayName} />
            <AvatarFallback className="bg-sidebar-accent text-sidebar-accent-foreground">
              {user?.name?.trim() ? initials : <UserRound aria-hidden="true" className="size-4" />}
            </AvatarFallback>
          </Avatar>
          <span className="flex min-w-0 flex-1 flex-col items-start group-data-[collapsible=icon]:hidden">
            <span className="w-full truncate text-sm font-medium">{displayName}</span>
            {open && user?.email && user.name && (
              <span className="w-full truncate text-xs text-sidebar-foreground/65">{user.email}</span>
            )}
          </span>
        </DropdownMenuTrigger>
        <DropdownMenuContent
          side="top"
          align="start"
          className="w-60"
          onPointerEnter={() => {
            pointerWithinMenu.current = true
            cancelClose()
          }}
          onPointerLeave={() => {
            pointerWithinMenu.current = false
            scheduleClose()
          }}
        >
          <DropdownMenuGroup>
            <DropdownMenuLabel className="font-normal">
              {/* <span className="block truncate text-sm font-medium">{displayName}</span> */}
              {user?.email && <span className="mt-0.5 block truncate text-xs text-muted-foreground">{user.email}</span>}
            </DropdownMenuLabel>
          </DropdownMenuGroup>
          <DropdownMenuSeparator />
          <DropdownMenuItem render={<Link href="/settings" />}>
            <Settings aria-hidden="true" />
            {t("settings")}
          </DropdownMenuItem>
          <DropdownMenuItem render={<Link href="/my-voices" />}>
            <Volume2 aria-hidden="true" />
            {tUser("myVoices")}
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          <SignOutButton menuItem />
        </DropdownMenuContent>
      </DropdownMenu>
    </SidebarMenuItem>
  )
}
