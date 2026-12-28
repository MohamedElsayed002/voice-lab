import { components } from "@/lib/api/schema";

type HistoryDTO = components["schemas"]["GenerationHistoryItem"]

export interface History {
    id: string 
    voiceName: string 
    provider: string 
    createdAt: string 
    lastActivity: string
    text: string
    audioUrl: string 
    generationStatus: string
}


export function mapAllHistory(dto: HistoryDTO): History {
    return {
        id: dto.id,
        voiceName: dto.voice_name,
        provider: dto.provider,
        createdAt: dto.created_at,
        lastActivity: dto.last_activity,
        text: dto.text,
        audioUrl: dto.audio_url || '',
        generationStatus: dto.generation_status
    }
}