"use server"

import { getApiAccessToken } from "@/lib/auth/session"
import { api } from "@/lib/api/client"
import type { components } from "@/lib/api/schema"
import { mapAllVoice } from "@/mappers/all-voices"
import { VoiceMetadata } from "@/types/voices"
import { mapAllHistory } from "@/mappers/history"

export async function createVoice(formData: FormData) {
  const token = await getApiAccessToken()
  if (!token) throw new Error("Sign in to create a voice.")

  const { data, error, response } = await api.POST("/voices/", {
    headers: { Authorization: `Bearer ${token}` },
    body: formData as unknown as components["schemas"]["Body_create_voice_voices__post"],
    cache: "no-store",
  })

  if (error || !response.ok) {
    throw new Error(`Could not create voice (${response.status}).`)
  }

  return data
}

export async function generationStatus(generation_id: string) {
  const token = await getApiAccessToken()
  if (!token) throw new Error("Sign in to get status")

  const { data } = await api.GET('/generation/{generation_id}', {
    headers: {
      Authorization: `Bearer ${token}`
    },
    params: {
      path: { generation_id }
    }
  })

  return data
}


export async function getVoices() {

  const token = await getApiAccessToken()


  const { data, error, response } = await api.GET("/voices/", {
    headers: { Authorization: `Bearer ${token}` }
  })

  if (error || !response.ok) {
    throw new Error("Could not load voices from the API.")
  }

  return data?.map(mapAllVoice) ?? []
}

export async function getUserCustomVoices() {
  const token = await getApiAccessToken()
  if (!token) throw new Error("Sign in to load your custom voices.")

  const { data, error, response } = await api.GET("/voices/me/custom", {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  })

  if (error || !response.ok) {
    throw new Error(`Could not load custom voices (${response.status}).`)
  }

  return data ?? []
}

export async function getUserCustomVoice(voiceId: string) {
  const token = await getApiAccessToken()
  if (!token) throw new Error("Sign in to load this custom voice.")

  const { data, error, response } = await api.GET(
    "/voices/me/custom/{voice_id}",
    {
      params: { path: { voice_id: voiceId } },
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    },
  )

  if (error || !response.ok) {
    throw new Error(`Could not load custom voice (${response.status}).`)
  }

  return data
}



export async function generateTTS(
  voice_id: string,
  language: string,
  provider: string,
  text: string,
  metadata: VoiceMetadata | undefined,
  idempotencyKey: string,
) {
  const token = await getApiAccessToken()
  if (!token) throw new Error("Sign in to generate speech.")
  const { data, response, error } = await api.POST("/generation", {
    headers: {
      Authorization: `Bearer ${token}`,
    },
    params: { header: { "Idempotency-Key": idempotencyKey } },
    body: {
      language,
      voice_id,
      provider,
      text,
      ...(metadata && { metadata }),
    },
  })


  if (!response.ok || error) {
    const details =
      error && typeof error === "object" && "message" in error &&
        typeof error.message === "string"
        ? error.message
        : error
          ? JSON.stringify(error)
          : response.statusText
    throw new Error(`Speech generation failed (${response.status}): ${details}`)
  }

  return data
}

export async function getUserGenerationHistory() {
  const token = await getApiAccessToken()
  if (!token) throw new Error("Sign in to view your generation history.")

  const { data, error, response } = await api.GET("/generation/history", {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  })

  if (error || !response.ok) {
    throw new Error(`Could not load generation history (${response.status}).`)
  }


  return data.map(mapAllHistory) ?? []
}
