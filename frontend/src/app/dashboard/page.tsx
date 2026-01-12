import { redirect } from 'next/navigation';

/**
 * Dashboard page - redirects to portfolio as the main view
 */
export default function DashboardPage() {
  redirect('/portfolio');
}
