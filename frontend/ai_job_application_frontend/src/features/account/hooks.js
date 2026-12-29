import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { queryKeys } from '@/api/queryKeys'

import { accountApi } from './api'

export function useProfile() {
  return useQuery({ queryKey: queryKeys.account.profile(), queryFn: accountApi.getProfile })
}

export function useUpdateProfile() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: accountApi.updateProfile,
    onSuccess: (profile) => queryClient.setQueryData(queryKeys.account.profile(), profile),
  })
}

export function useSettings() {
  return useQuery({ queryKey: queryKeys.account.settings(), queryFn: accountApi.getSettings })
}

export const sameCompany = (a, b) => a.trim().toLowerCase() === b.trim().toLowerCase()

/** Hide a company everywhere, or show it again: mutate({ company, hidden }). */
export function useHideCompany() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ company, hidden }) => {
      // Read the list first: another tab may have changed it.
      const { hidden_companies: current } = await accountApi.getSettings()
      const others = current.filter((name) => !sameCompany(name, company))
      return accountApi.updateSettings({
        hidden_companies: hidden ? [...others, company] : others,
      })
    },
    onSuccess: (settings, { company, hidden }) => {
      queryClient.setQueryData(queryKeys.account.settings(), settings)
      queryClient.invalidateQueries() // jobs, digest, skills, automation: all leave it out
      toast.success(
        hidden
          ? `Jobs from ${company} are hidden. Undo in Settings.`
          : `${company} is shown again.`,
      )
    },
    onError: (error) => toast.error(error.message),
  })
}

export function useUpdateSettings() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: accountApi.updateSettings,
    onSuccess: (settings) => queryClient.setQueryData(queryKeys.account.settings(), settings),
  })
}
