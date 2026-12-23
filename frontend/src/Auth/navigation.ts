/**
 * Where to send the user after signing in: only ever a path on this site.
 * Anything else (other origins, "//host", "/\host") becomes the dashboard.
 */
export function safeNextPath(next: string | null | undefined): string {
    // Browsers read "\" as "/" and drop control characters, so "/\t/host" is another site.
    // eslint-disable-next-line no-control-regex
    if (!next || !next.startsWith('/') || next.startsWith('//') || /[\\\x00-\x1f]/.test(next)) return '/';
    const url = new URL(next, window.location.origin);
    if (url.origin !== window.location.origin || url.pathname === '/login') return '/';
    return next;
}

/** The API endpoint that starts signing in with a provider. */
export const loginUrl = (providerId: string, next: string) =>
    `/api/auth/login/${encodeURIComponent(providerId)}?next=${encodeURIComponent(safeNextPath(next))}`;

/** Leaves the app for another page (not a client-side route). */
export const navigateTo = (url: string) => window.location.assign(url);
