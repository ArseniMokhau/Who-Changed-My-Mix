import { Header } from '@/components/Header';
import { RegisterPanel } from '@/components/RegisterPanel';
import { SongsTable } from '@/components/SongsTable';
import { StatCards } from '@/components/StatCards';
import { VerificationsTable } from '@/components/VerificationsTable';
import { VerifyPanel } from '@/components/VerifyPanel';

export default function Dashboard() {
  return (
    <main className="mx-auto w-full max-w-6xl space-y-6 px-4 py-6 sm:px-6 sm:py-8">
      <Header />
      <StatCards />
      <div className="grid gap-6 lg:grid-cols-2">
        <VerifyPanel />
        <RegisterPanel />
      </div>
      <VerificationsTable />
      <SongsTable />
    </main>
  );
}
