import api from "./Config/AxiosConfig";

/**
 * Auth APIs. The session is an HttpOnly cookie, so there are no tokens here.
 */
export const AuthApi = {
    /**
     * The sign-in providers this PlayHub instance offers.
     */
    getConfig: async function (): Promise<AuthConfigType> {
        const response = await api.request({
            url: `/auth/config`,
            method: "GET",
        });

        // A proxy that doesn't route /api can answer with a web page instead.
        const config = response.data?.msg;
        if (!Array.isArray(config?.providers)) throw new Error('Unexpected response from /api/auth/config');
        return config;
    },
    /**
     * Returns the signed-in user. Fails with 401 when signed out, 403 if the
     * account isn't allowed to use this PlayHub instance.
     */
    getMe: async function (): Promise<AuthUserType> {
        const response = await api.request({
            url: `/auth/me`,
            method: "GET",
        });

        const user = response.data?.msg;
        if (!user?.uid) throw new Error('Unexpected response from /api/auth/me');
        return user;
    },
    logout: async function (): Promise<void> {
        await api.request({
            url: `/auth/logout`,
            method: "POST",
        });
    }
}

// --------TYPES------------

export interface AuthUserType {
    uid: string;
    email: string | null;
    name: string | null;
    picture: string | null;
}

export interface AuthProviderType {
    id: string;
    name: string;
}

export interface AuthConfigType {
    configured: boolean;
    providers: AuthProviderType[];
}
