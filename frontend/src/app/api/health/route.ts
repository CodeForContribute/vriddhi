/**
 * Tensor Portfolio - Frontend Health Check API
 *
 * Returns health status for the frontend application.
 * Used by container orchestrators for health probes.
 */

import { NextResponse } from 'next/server';

const startTime = Date.now();

export async function GET() {
  const uptime = Math.floor((Date.now() - startTime) / 1000);

  return NextResponse.json({
    status: 'healthy',
    service: 'tensor-portfolio-frontend',
    version: process.env.NEXT_PUBLIC_VERSION || '1.0.0',
    environment: process.env.NEXT_PUBLIC_ENVIRONMENT || 'development',
    timestamp: new Date().toISOString(),
    uptime_seconds: uptime,
  });
}
