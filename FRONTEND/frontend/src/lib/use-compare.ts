import { useRouter } from 'next/navigation';
import { useCreateComparison } from '@/api/hooks';

/** Starts a comparison and opens its page, where the result appears. */
export function useCompare() {
  const router = useRouter();
  const create = useCreateComparison();
  const compare = (originalId: string, suspect: string | File) =>
    create.mutate({ originalId, suspect }, { onSuccess: ({ id }) => router.push(`/comparisons/${id}`) });
  // The button stays busy until the next page is there.
  return { compare, busy: create.isPending || create.isSuccess, error: create.error };
}
