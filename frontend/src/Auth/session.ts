/**
 * Lets the HTTP client and websockets report that the API no longer accepts
 * the session, without importing AuthStore (which itself uses the client).
 */
type SessionListener = {
    /** The API says nobody is signed in (HTTP 401, websocket close 4401). */
    onExpired: () => void;
    /** The API refused a request (HTTP 403): the account may have lost access. */
    onForbidden: () => void;
};

let listener: SessionListener | null = null;

export function setSessionListener(next: SessionListener) {
    listener = next;
}

export const reportSessionExpired = () => listener?.onExpired();
export const reportForbidden = () => listener?.onForbidden();
