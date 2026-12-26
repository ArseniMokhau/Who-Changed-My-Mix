import type { Metadata } from 'next';
import { Versions } from '@/components/Versions';

export const metadata: Metadata = { title: 'Versions · Who changed my mix?' };

export default function Page() {
  return <Versions />;
}
