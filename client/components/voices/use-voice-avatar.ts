import { useMemo} from "react"
import { createAvatar} from "@dicebear/core"
import { 
    adventurer,
    bottts,
    pixelArt,
    botttsNeutral,
    glass,
    adventurerNeutral,
    bigEars, // nice
    bigEarsNeutral,
    bigSmile,
    avataaars,
    avataaarsNeutral,
    croodles,
    croodlesNeutral,
    dylan,
    toonHead,
    openPeeps,
    funEmoji,
    notionists
} from "@dicebear/collection"

export function useVoiceAvatar(seed: string) {
    return useMemo(() => {
        return createAvatar(notionists, {
            seed,
            size: 128
        }).toDataUri()
    },[seed])
}
