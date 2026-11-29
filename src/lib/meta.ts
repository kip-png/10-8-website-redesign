/** Maps a route or content kind to the right generated social card. */
export function ogFor(route: string, kind?: string): string {
  const exact: Record<string, string> = {
    '/products': '/og/products.png',
    '/products/arsenal-in-car': '/og/arsenal-in-car.png',
    '/products/arsenal-mk2-body-camera': '/og/arsenal-mk2-body-camera.png',
    '/products/multi-camera-coverage': '/og/multi-camera-coverage.png',
    '/products/arsenal-storage-server': '/og/arsenal-storage-server.png',
    '/evidence-management/on-premises-workflow': '/og/software.png',
    '/body-cameras/no-monthly-fees': '/og/no-monthly-fees.png',
    '/why-no-contracts': '/og/no-monthly-fees.png',
    '/agency-deployments': '/og/agency-deployments.png',
    '/about': '/og/about.png',
    '/support': '/og/support.png',
  };
  if (exact[route]) return exact[route];

  if (route.startsWith('/compare') || route.startsWith('/solutions')) return '/og/compare.png';
  if (route.startsWith('/support')) return '/og/support.png';
  if (route.startsWith('/agency-deployments')) return '/og/agency-deployments.png';
  if (route.startsWith('/about')) return '/og/about.png';
  if (route.startsWith('/products')) return '/og/products.png';

  switch (kind) {
    case 'product':
      return '/og/products.png';
    case 'comparison':
      return '/og/compare.png';
    case 'form':
      return '/og/support.png';
    default:
      return '/og/default.png';
  }
}
