import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { isSongSettled, songsInFlight } from '@/lib/format';
import { aiOutcome } from '@/lib/headline';
import { getChainStatus } from './blockchain';
import { createComparison, getComparison } from './comparisons';
import { checkIntegrity } from './integrity';
import { getSong, listSongs, registerSong } from './songs';
import {
  createTrack,
  getTrackHistory,
  listTracks,
  proposeVersion,
  sendSignature,
} from './versions';
import { getWorkerStatus } from './worker';
import { requestSignature } from '@/lib/signing';
import type { Version } from './types';
import { createVerification, getVerification, listVerifications } from './verifications';

// Poll quickly while something is on its way, slowly otherwise.
const FAST_MS = 2_000;
const SLOW_MS = 15_000;

const keys = {
  songs: ['songs'] as const,
  song: (id: string) => ['songs', id] as const,
  verifications: ['verifications'] as const,
  verification: (id: string) => ['verifications', id] as const,
  chain: ['blockchain'] as const,
  tracks: ['tracks'] as const,
  track: (id: string) => ['tracks', id] as const,
  comparison: (id: string) => ['comparisons', id] as const,
  worker: ['worker'] as const,
};

export function useChainStatus() {
  return useQuery({ queryKey: keys.chain, queryFn: getChainStatus, refetchInterval: 5_000 });
}

export function useWorkerStatus() {
  return useQuery({ queryKey: keys.worker, queryFn: getWorkerStatus, refetchInterval: 5_000 });
}

export function useSongs() {
  return useQuery({
    queryKey: keys.songs,
    queryFn: () => listSongs(),
    refetchInterval: (query) =>
      query.state.data && songsInFlight(query.state.data.counts) > 0 ? FAST_MS : SLOW_MS,
  });
}

export function useSong(id: string | null) {
  return useQuery({
    queryKey: keys.song(id ?? ''),
    queryFn: () => getSong(id!),
    enabled: id !== null,
    refetchInterval: (query) =>
      query.state.data && isSongSettled(query.state.data.status) ? false : FAST_MS,
  });
}

export function useVerifications() {
  return useQuery({
    queryKey: keys.verifications,
    queryFn: () => listVerifications(),
    refetchInterval: (query) => {
      const now = new Date();
      const waiting = query.state.data?.items.some((v) => aiOutcome(v.ai, v.createdAt, now).kind === 'pending');
      return waiting ? FAST_MS : SLOW_MS;
    },
  });
}

export function useVerification(id: string | null) {
  return useQuery({
    queryKey: keys.verification(id ?? ''),
    queryFn: () => getVerification(id!),
    enabled: id !== null,
    refetchInterval: (query) => {
      const data = query.state.data;
      return !data || aiOutcome(data.ai, data.createdAt, new Date()).kind === 'pending' ? FAST_MS : false;
    },
  });
}

export function useRegisterSong() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: registerSong,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.songs }),
  });
}

export function useCreateVerification() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createVerification,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.verifications }),
  });
}

export function useTracks() {
  return useQuery({ queryKey: keys.tracks, queryFn: () => listTracks() });
}

export function useTrackHistory(id: string | null) {
  return useQuery({
    queryKey: keys.track(id ?? ''),
    queryFn: () => getTrackHistory(id!),
    enabled: id !== null,
    refetchInterval: (query) =>
      query.state.data?.versions.some((v) => v.status === 'PENDING' || v.status === 'SUBMITTED') ? FAST_MS : SLOW_MS,
  });
}

export function useCreateTrack() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createTrack,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.tracks }),
  });
}

/** Uploads a version. It still needs the author's signature. */
export function useProposeVersion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: proposeVersion,
    onSuccess: (version) => queryClient.invalidateQueries({ queryKey: keys.track(version.trackId) }),
  });
}

/** Asks the wallet to sign a version. `file` is only there right after the upload. */
export function useSignVersion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ version, file }: { version: Version; file?: File }) =>
      sendSignature(version.id, await requestSignature(version, file)),
    onSuccess: (version) => queryClient.invalidateQueries({ queryKey: keys.track(version.trackId) }),
  });
}

/** The report comes first. The text of the language model may follow a little later. */
export function useComparison(id: string) {
  return useQuery({
    queryKey: keys.comparison(id),
    queryFn: () => getComparison(id),
    refetchInterval: (query) => {
      const data = query.state.data;
      return !data || data.status === 'PENDING' || data.textStatus === 'WRITING' ? FAST_MS : false;
    },
  });
}

export function useCreateComparison() {
  return useMutation({ mutationFn: createComparison });
}

export function useCheckIntegrity() {
  return useMutation({ mutationFn: checkIntegrity });
}
