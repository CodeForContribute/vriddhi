import type { Metadata } from 'next';
import { Inter } from 'next/font/google';
import './globals.css';
import { Providers } from './providers';
import { Sidebar } from '@/components/ui/sidebar';
import { Header } from '@/components/ui/header';
import { AuthGuard } from '@/components/auth-guard';

const inter = Inter({ subsets: ['latin'] });

export const metadata: Metadata = {
  title: 'Tensor Portfolio - Smart Portfolio Optimization',
  description: 'AI-powered portfolio optimization for Indian investors using tensor network methods',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={inter.className}>
        <Providers>
          <AuthGuard
            sidebar={<Sidebar />}
            header={<Header />}
          >
            {children}
          </AuthGuard>
        </Providers>
      </body>
    </html>
  );
}
