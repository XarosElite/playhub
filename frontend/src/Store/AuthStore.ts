import { makeAutoObservable, runInAction } from "mobx";
import { createContext } from "react";
import { isAxiosError } from "axios";

import { AuthApi, AuthUserType } from "../Api/Auth";
import { loginUrl, navigateTo, safeNextPath } from "../Auth/navigation";
import { setSessionListener } from "../Auth/session";

/** Why the user isn't signed in, when there's something to tell them. */
export type SessionProblem = 'session_expired' | 'not_allowed' | 'unreachable';

const NEXT_KEY = 'playhub-login-next';

/**
 * Holds the signed-in user. The session itself is an HttpOnly cookie set by
 * the API, so whether there is one is only known by asking /auth/me.
 */
class AuthStore {
    public user: AuthUserType | null = null;
    // True until the API has confirmed (or ruled out) a session on page load.
    public initializing: boolean = true;
    // True once the browser is on its way to the sign-in provider.
    public signingIn: boolean = false;
    public problem: SessionProblem | null = null;

    private recheck: Promise<void> | null = null;

    constructor() {
        makeAutoObservable<AuthStore, 'recheck'>(this, { recheck: false }, { autoBind: true });

        setSessionListener({ onExpired: this.sessionExpired, onForbidden: this.checkAccess });
        this.restore();
    }

    /** Works out who is signed in. Never throws; see `problem`. */
    public async restore(): Promise<void> {
        this.initializing = true;
        let user: AuthUserType | null = null;
        let problem: SessionProblem | null = null;
        try {
            user = await AuthApi.getMe();
        } catch (error) {
            const status = isAxiosError(error) ? error.response?.status : undefined;
            if (status === 403) problem = 'not_allowed';
            // 401: signed out. 503: sign-in isn't configured, which the login page explains.
            else if (status !== 401 && status !== 503) problem = 'unreachable';
        }
        runInAction(() => {
            this.user = user;
            this.problem = problem;
            this.initializing = false;
        });
    }

    /** Leaves for the provider's sign-in page; the API brings the user back to `next`. */
    public signIn(providerId: string, next: string) {
        this.signingIn = true;
        // The API doesn't return `next` when signing in fails; remember it for another try.
        sessionStorage.setItem(NEXT_KEY, safeNextPath(next));
        navigateTo(loginUrl(providerId, next));
    }

    /** Where the last sign-in attempt was headed. */
    public lastNext(): string {
        return safeNextPath(sessionStorage.getItem(NEXT_KEY));
    }

    /** The user came back without finishing, e.g. with the Back button. */
    public signInAbandoned() {
        this.signingIn = false;
    }

    public clearProblem() {
        this.problem = null;
    }

    /** Throws if the API couldn't be told, as the session is then still valid. */
    public async signOut(): Promise<void> {
        await AuthApi.logout();
        runInAction(() => {
            this.user = null;
            this.problem = null;
        });
    }

    // ---------------------------------------------------------------------

    private sessionExpired() {
        // Requests still in flight when the user signs out also end up here.
        if (!this.user) return;
        this.user = null;
        this.problem = 'session_expired';
    }

    /** After a 403: signs out only if the account itself has lost access. */
    private checkAccess(): Promise<void> {
        this.recheck ??= AuthApi.getMe()
            .then(() => undefined, error => {
                const status = isAxiosError(error) ? error.response?.status : undefined;
                if (status === 401) this.sessionExpired();
                if (status === 403) this.accessLost();
            })
            .finally(() => { this.recheck = null; });
        return this.recheck;
    }

    private accessLost() {
        if (!this.user) return;
        this.user = null;
        this.problem = 'not_allowed';
    }
}

export const authStore = new AuthStore();
export const AuthContext = createContext(authStore);
