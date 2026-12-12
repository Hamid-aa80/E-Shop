import { useSyncExternalStore } from "react";

const BASE_URL = import.meta.env.VITE_DJANGO_BASE_URL ?? "";
const listeners = new Set();
let authState = { status: "loading", version: 0 };
let csrfToken = null;
let hasRefreshCookie = false;
let csrfPromise = null;
let refreshPromise = null;
let initialization = null;
let loggingOut = false;

const setAuthStatus = (status, newSession = false) => {
    if (status === authState.status && !newSession) return;
    authState = { status, version: authState.version + 1 };
    listeners.forEach((listener) => listener());
};

const subscribe = (listener) => {
    listeners.add(listener);
    return () => listeners.delete(listener);
};

export const useAuth = () => useSyncExternalStore(subscribe, () => authState);
export const getAuthVersion = () => authState.version;

export const fetchWithRetry = async (url, options = {}, retries = 3, delay = 1000) => {
    const method = (options.method || "GET").toUpperCase();
    const canRetry = ["GET", "HEAD", "OPTIONS"].includes(method);
    let remainingRetries = canRetry ? retries : 0;
    let wait = delay;

    while (true) {
        let response;
        try {
            response = await fetch(url, options);
        } catch (error) {
            if (remainingRetries === 0) throw error;
            remainingRetries -= 1;
            await new Promise((resolve) => setTimeout(resolve, wait));
            wait *= 2;
            continue;
        }

        if (response.status !== 503 || remainingRetries === 0) return response;
        remainingRetries -= 1;
        await new Promise((resolve) => setTimeout(resolve, wait));
        wait *= 2;
    }
};

const getCsrfToken = async (refreshStatus = false) => {
    if (csrfToken && !refreshStatus) return csrfToken;
    if (!csrfPromise) {
        csrfPromise = fetch(`${BASE_URL}/api/auth/csrf/`, { credentials: "include" })
            .then(async (response) => {
                if (!response.ok) throw new Error("Unable to initialize security token.");
                const data = await response.json();
                csrfToken = data.csrfToken;
                hasRefreshCookie = data.hasRefresh;
                return csrfToken;
            })
            .finally(() => { csrfPromise = null; });
    }
    return csrfPromise;
};

const sendRequest = async (url, options = {}) => {
    const method = (options.method || "GET").toUpperCase();
    const headers = new Headers(options.headers);
    const unsafe = !["GET", "HEAD", "OPTIONS"].includes(method);
    if (unsafe) {
        headers.set("X-CSRFToken", await getCsrfToken());
    }
    const response = await fetchWithRetry(url, { ...options, headers, credentials: "include" });
    if (unsafe && response.status === 403) {
        const error = await response.clone().json().catch(() => null);
        if (typeof error?.detail === "string" && error.detail.startsWith("CSRF Failed:")) {
            headers.set("X-CSRFToken", await getCsrfToken(true));
            return fetchWithRetry(url, { ...options, headers, credentials: "include" });
        }
    }
    return response;
};

const refreshAccessToken = () => {
    if (!refreshPromise) {
        const refresh = async () => {
            const session = await sendRequest(`${BASE_URL}/api/auth/session/`);
            if (session.ok) return true;
            if (session.status !== 401) throw new Error("Unable to verify your session.");
            await getCsrfToken(true);
            if (!hasRefreshCookie) return false;
            const response = await sendRequest(`${BASE_URL}/api/auth/refresh/`, { method: "POST" });
            if (response.status === 401) return false;
            if (!response.ok) throw new Error("Unable to refresh your session.");
            return true;
        };
        refreshPromise = (navigator.locks
            ? navigator.locks.request("eshop-token-refresh", refresh)
            : refresh())
            .finally(() => { refreshPromise = null; });
    }
    return refreshPromise;
};

export const authFetch = async (url, options = {}) => {
    const response = await sendRequest(url, options);
    if (response.status !== 401) return response;
    if (loggingOut) return response;
    if (await refreshAccessToken()) {
        const retry = await sendRequest(url, options);
        if (retry.status === 401) setAuthStatus("anonymous");
        return retry;
    }
    setAuthStatus("anonymous");
    return response;
};

export const initializeAuth = () => {
    if (!initialization) {
        localStorage.removeItem("access_Token");
        localStorage.removeItem("refresh_Token");
        initialization = authFetch(`${BASE_URL}/api/auth/session/`)
            .then((response) => {
                if (response.ok) setAuthStatus("authenticated");
                else if (response.status === 401) setAuthStatus("anonymous");
                else throw new Error("Unable to verify your session.");
            })
            .catch((error) => {
                console.error("Session initialization failed:", error);
                setAuthStatus("error");
            });
    }
    return initialization;
};

export const login = async (credentials) => {
    await initializeAuth();
    const response = await sendRequest(`${BASE_URL}/api/auth/login/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(credentials),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Login failed. Please try again.");
    csrfToken = data.csrfToken;
    hasRefreshCookie = true;
    setAuthStatus("authenticated", true);
};

export const logout = async () => {
    loggingOut = true;
    try {
        if (refreshPromise) await refreshPromise;
        const response = await sendRequest(`${BASE_URL}/api/auth/logout/`, { method: "POST" });
        if (!response.ok) throw new Error("Unable to sign out. Please try again.");
        hasRefreshCookie = false;
        setAuthStatus("anonymous");
    } finally {
        loggingOut = false;
    }
};
