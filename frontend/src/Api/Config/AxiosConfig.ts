import axios, { AxiosError } from 'axios';

import { reportForbidden, reportSessionExpired } from '../../Auth/session';

// initializing the axios instance with custom configs
// Requests are same-origin, so the browser attaches the session cookie itself.
const api = axios.create({
    baseURL: '/api'
});

// defining a custom error handler for all APIs
const errorHandler = (error: AxiosError<{ detail?: unknown }>) => {
    const statusCode = error.response?.status

    if (error.config?.url?.startsWith('/auth/')) {
        // AuthStore and the login page handle these themselves.
    } else if (statusCode === 401) {
        // The session is over: this sends the user back to the login page.
        reportSessionExpired();
    } else if (statusCode === 403) {
        // Either this one action isn't allowed (the caller shows why) or the
        // account lost its access; AuthStore finds out which.
        reportForbidden();
    } else {
        console.error(error)
    }

    return Promise.reject(error);
}

// registering the custom error handler to the
// "api" axios instance
api.interceptors.response.use(undefined, errorHandler);


export default api;
