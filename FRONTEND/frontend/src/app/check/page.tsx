import type { Metadata } from 'next';
import { FileCheck } from '@/components/FileCheck';

export const metadata: Metadata = { title: 'Check a file · Who changed my mix?' };

export default function Page() {
  return <FileCheck />;
}
