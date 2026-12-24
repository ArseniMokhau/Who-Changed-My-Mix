import type { Metadata } from 'next';
import { ComparisonResult } from '@/components/ComparisonResult';

export const metadata: Metadata = { title: 'Comparison · Who changed my mix?' };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ComparisonResult id={id} />;
}
