import { reportSessionExpired } from "../Auth/session";

/** Close code the API uses when nobody is signed in or the session expires. */
export const WS_UNAUTHORIZED = 4401;

/**
 * Opens a websocket to the API. The browser sends the session cookie with the
 * handshake; without a valid session the API closes with WS_UNAUTHORIZED,
 * which signs the user out here, so don't reconnect after it. `onReady` runs
 * once messages can be sent.
 */
export function openAuthedSocket(path: string, onReady?: (ws: WebSocket) => void): WebSocket {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${protocol}//${window.location.host}/api${path}`);

    ws.addEventListener("open", () => onReady?.(ws));
    ws.addEventListener("close", event => {
        if (event.code === WS_UNAUTHORIZED) reportSessionExpired();
    });

    return ws;
}
