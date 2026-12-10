export const saveToken = (token) => {
    localStorage.setItem("access_Token", token.access);
    localStorage.setItem("refresh_Token", token.refresh);
};

export const clearToken = () => {
    localStorage.removeItem("access_Token");
    localStorage.removeItem("refresh_Token");
};

export const getAccessToken = () => {
    return localStorage.getItem("access_Token");
};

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

let refreshPromise = null;

const refreshAccessToken = () => {
    const refresh = localStorage.getItem("refresh_Token");
    if (!refresh) return Promise.resolve(false);
    if (!refreshPromise) {
        const baseUrl = import.meta.env.VITE_DJANGO_BASE_URL ?? "";
        refreshPromise = fetch(`${baseUrl}/api/token/refresh/`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ refresh }),
        })
            .then(async (response) => {
                if (!response.ok) return false;
                const data = await response.json();
                localStorage.setItem("access_Token", data.access);
                if (data.refresh) localStorage.setItem("refresh_Token", data.refresh);
                return true;
            })
            .catch(() => false)
            .finally(() => {
                refreshPromise = null;
            });
    }
    return refreshPromise;
};

const sendAuthorized = (url, options) => {
    const token = getAccessToken();
    const headers = options.headers ? { ...options.headers } : {};
    if (token) headers["Authorization"] = `Bearer ${token}`;
    headers["Content-Type"] = "application/json";
    return fetchWithRetry(url, { ...options, headers });
};

export const authFetch = async (url, options = {}) => {
    const hadToken = Boolean(getAccessToken());
    const response = await sendAuthorized(url, options);
    if (response.status !== 401 || !hadToken) return response;

    // A 401 means the request was rejected, so retrying it once is safe even for POSTs.
    if (await refreshAccessToken()) return sendAuthorized(url, options);

    clearToken();
    if (window.location.pathname !== "/login") window.location.assign("/login");
    return response;
};
