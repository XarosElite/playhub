import { useCallback, useContext, useEffect, useState } from "react";
import { observer } from "mobx-react";
import { Location, useLocation, useNavigate } from "react-router-dom";
import {
    ActionIcon,
    Alert,
    Button,
    Image,
    Loader,
    Paper,
    Stack,
    Text,
    Title,
    Tooltip,
    useMantineColorScheme,
} from "@mantine/core";
import { IconAlertCircle, IconLogin2, IconMoon, IconSun } from "@tabler/icons-react";

import { AuthApi, AuthConfigType } from "../Api/Auth";
import { AuthContext, SessionProblem } from "../Store/AuthStore";
import { safeNextPath } from "../Auth/navigation";
import Redirect from "../Auth/Redirect";

import bannerLight from '/playhub_logo_light.svg';
import bannerDark from '/playhub_logo_dark.svg';

import classes from './Login.module.scss';

const NOT_ALLOWED = 'This account is not allowed to access PlayHub. Try another account, or ask the host to add you.';

// /login?error=<code>, set by the API when signing in fails.
const SIGN_IN_ERRORS = new Map([
    ['access_denied', 'Sign-in was cancelled.'],
    ['not_allowed', NOT_ALLOWED],
    ['email_unverified', "Your account's email address isn't verified. Verify it with your sign-in provider, then try again."],
    ['expired', 'Signing in took too long. Please try again.'],
    ['failed', 'Sign-in failed. Please try again.'],
]);

const SESSION_PROBLEMS: Partial<Record<SessionProblem, string>> = {
    session_expired: 'Your session has expired. Sign in again to continue.',
    not_allowed: NOT_ALLOWED,
};

const GoogleIcon = () => (
    <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true">
        <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/>
        <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/>
        <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-7.9l-6.5 5C9.5 39.6 16.2 44 24 44z"/>
        <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/>
    </svg>
);

/** The sign-in providers on offer, or why they can't be shown. */
const useAuthConfig = () => {
    const [config, setConfig] = useState<AuthConfigType | 'loading' | 'unreachable'>('loading');
    const load = useCallback(() => {
        setConfig('loading');
        return AuthApi.getConfig().then(setConfig, () => setConfig('unreachable'));
    }, []);
    useEffect(() => { load(); }, [load]);
    return { config, load };
};

const Login = observer(() => {
    const authStore = useContext(AuthContext);
    const location = useLocation();
    const navigate = useNavigate();
    const { config, load } = useAuthConfig();

    const { setColorScheme, colorScheme } = useMantineColorScheme();
    const darkMode = colorScheme === 'dark';

    // Browsers may restore this page as it was left when the user goes back.
    useEffect(() => {
        const onPageShow = (event: PageTransitionEvent) => { if (event.persisted) authStore.signInAbandoned(); };
        window.addEventListener('pageshow', onPageShow);
        return () => window.removeEventListener('pageshow', onPageShow);
    }, [authStore]);

    const errorCode = new URLSearchParams(location.search).get('error');
    const from = (location.state as { from?: Location } | null)?.from;
    // After a failed attempt the API only knows the error, so use where that attempt was headed.
    const next = from ? safeNextPath(from.pathname + from.search) : errorCode ? authStore.lastNext() : '/';

    // Already signed in: go where the user was headed.
    if (authStore.user) {
        return <Redirect to={next} replace />;
    }

    const loading = authStore.initializing || config === 'loading';
    const unreachable = !loading && (config === 'unreachable' || authStore.problem === 'unreachable');
    const providers = !loading && !unreachable && config !== 'unreachable' && config.configured ? config.providers : [];

    const error = errorCode
        ? SIGN_IN_ERRORS.get(errorCode) ?? SIGN_IN_ERRORS.get('failed')
        : authStore.problem && SESSION_PROBLEMS[authStore.problem];

    const dismissError = () => {
        authStore.clearProblem();
        navigate('/login', { replace: true, state: { from: from ?? { pathname: next, search: '' } } });
    };

    // The session check may have failed too, so repeat both.
    const retry = () => {
        load();
        authStore.restore();
    };

    return (
        <div className={classes.page}>
            <Tooltip label='Toggle color theme'>
                <ActionIcon
                    className={classes.themeToggle}
                    variant={darkMode ? 'outline' : 'filled'}
                    color={darkMode ? 'green' : 'green.6'}
                    size="md"
                    aria-label="Toggle color theme"
                    onClick={() => setColorScheme(darkMode ? 'light' : 'dark')}
                >
                    {darkMode ? <IconMoon stroke={1} /> : <IconSun stroke={1} />}
                </ActionIcon>
            </Tooltip>

            <Paper className={classes.card} withBorder shadow="md" radius="md" p="xl">
                <Stack align="center" gap="lg">
                    <Image src={darkMode ? bannerDark : bannerLight} className={classes.logo} alt="PlayHub" />

                    <Stack gap={4} align="center">
                        <Title order={2}>Welcome back</Title>
                        <Text c="dimmed" size="sm" ta="center">
                            Sign in to manage your game servers
                        </Text>
                    </Stack>

                    {error && (
                        <Alert
                            color={errorCode === 'access_denied' || !errorCode ? 'yellow' : 'red'}
                            icon={<IconAlertCircle />}
                            w="100%"
                            withCloseButton
                            closeButtonLabel="Dismiss"
                            onClose={dismissError}
                        >
                            {error}
                        </Alert>
                    )}

                    {loading && <Loader aria-label="Loading sign-in options" />}

                    {unreachable && (
                        <Alert color="red" icon={<IconAlertCircle />} title="Can't reach the PlayHub server" w="100%">
                            <Stack gap="sm" align="flex-start">
                                It may still be starting up.
                                <Button size="xs" variant="light" color="red" onClick={retry}>Try again</Button>
                            </Stack>
                        </Alert>
                    )}

                    {!loading && !unreachable && providers.length === 0 && (
                        <Alert color="yellow" icon={<IconAlertCircle />} title="Sign-in is not configured" w="100%">
                            The host needs to set <code>OIDC_PROVIDERS</code> and its related settings, then restart the
                            API. The API's log says what is missing.
                        </Alert>
                    )}

                    {providers.length > 0 && (
                        <Stack gap="sm" w="100%">
                            {providers.map(provider => (
                                <Button
                                    key={provider.id}
                                    fullWidth
                                    size="md"
                                    variant="default"
                                    leftSection={provider.id === 'google' ? <GoogleIcon /> : <IconLogin2 size={18} stroke={1.5} />}
                                    disabled={authStore.signingIn}
                                    onClick={() => authStore.signIn(provider.id, next)}
                                >
                                    Continue with {provider.name}
                                </Button>
                            ))}
                        </Stack>
                    )}
                </Stack>
            </Paper>
        </div>
    );
});

export default Login;
