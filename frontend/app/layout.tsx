import './globals.css';
import { AuthProvider } from '../lib/auth';
import Nav from '../components/Nav';

export const metadata = {
  title: 'DSE Investor Intelligence Platform',
  description: 'Track, analyse and manage your Dar es Salaam Stock Exchange investments.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-950 text-slate-100">
        <AuthProvider>
          <Nav />
          <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
        </AuthProvider>
      </body>
    </html>
  );
}
