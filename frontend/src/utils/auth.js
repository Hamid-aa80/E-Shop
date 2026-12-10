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

export const authFetch = (url, options = {}) => {
    const token = getAccessToken();
    const headers = options.headers ? { ...options.headers } : {};
    if (token) headers["Authorization"] = `Bearer ${token}`;
    headers["Content-Type"] = "application/json";

    return fetchWithRetry(url, { ...options, headers });
};
