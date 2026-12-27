import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createAiToken, getAiAccess, revokeAiConnection, revokeAiToken, type AiTokenCreate } from '../api/aiAccess'

const KEY = ['ai-access']

export function useAiAccess() {
  return useQuery({ queryKey: KEY, queryFn: getAiAccess })
}

export function useCreateAiToken() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: AiTokenCreate) => createAiToken(body),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useRevokeAiToken() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => revokeAiToken(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useRevokeAiConnection() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (clientId: string) => revokeAiConnection(clientId),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
