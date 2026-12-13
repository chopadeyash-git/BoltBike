function publicOrigin() {
    const configured = import.meta.env.VITE_PUBLIC_APP_URL;
    if (configured) {
        try {
            const url = new URL(configured);
            if (url.protocol === 'https:' || url.protocol === 'http:') return url.origin;
        } catch {
            // Fall back to the current site if deployment configuration is invalid.
        }
    }
    return window.location.origin;
}

export const bookingPath = (id: number) => '/bikes/' + id + '?book=qr';

export function bookingUrl(id: number) {
    return publicOrigin() + bookingPath(id);
}

export function readBookingPath(value: string) {
    try {
        const url = new URL(value);
        if (url.origin !== publicOrigin() && url.origin !== window.location.origin) return null;
        const match = /^\/bikes\/([1-9]\d*)\/?$/.exec(url.pathname);
        if (!match || !Number.isSafeInteger(Number(match[1]))) return null;
        return bookingPath(Number(match[1]));
    } catch {
        return null;
    }
}
