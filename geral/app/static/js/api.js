window.PETiskoAPI = {
    async request(url, options = {}) {
        const headers = new Headers(options.headers || {});
        if (
            options.body
            && !(options.body instanceof FormData)
            && !headers.has("Content-Type")
        ) {
            headers.set("Content-Type", "application/json");
        }

        const token = localStorage.getItem("access_token")
            || sessionStorage.getItem("access_token");
        if (token) {
            localStorage.setItem("access_token", token);
            headers.set("Authorization", `Bearer ${token}`);
        }

        const response = await fetch(url, { ...options, headers });
        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
            const error = new Error(data.erro || data.msg || "Não foi possível concluir a solicitação.");
            error.status = response.status;
            throw error;
        }

        return data;
    },

    async requestBlob(url, options = {}) {
        const headers = new Headers(options.headers || {});
        const token = localStorage.getItem("access_token")
            || sessionStorage.getItem("access_token");
        if (token) {
            localStorage.setItem("access_token", token);
            headers.set("Authorization", `Bearer ${token}`);
        }

        const response = await fetch(url, { ...options, headers });
        if (!response.ok) {
            const data = await response.json().catch(() => ({}));
            const error = new Error(
                data.erro || data.msg || "Não foi possível carregar a foto."
            );
            error.status = response.status;
            throw error;
        }

        return response.blob();
    },

    logout() {
        localStorage.removeItem("access_token");
        localStorage.removeItem("usuario");
        sessionStorage.removeItem("access_token");
        sessionStorage.removeItem("usuario");
        window.location.assign("/login.html");
    },

    showMessage(element, message, type = "danger") {
        element.textContent = message;
        element.className = `alert alert-${type}`;
        element.hidden = false;
    }
};

const logoutLinks = document.querySelectorAll("[data-logout]");
const hasSavedToken = localStorage.getItem("access_token")
    || sessionStorage.getItem("access_token");

logoutLinks.forEach((link) => {
    link.hidden = !hasSavedToken;
});

document.addEventListener("click", (event) => {
    if (!(event.target instanceof Element)) {
        return;
    }

    if (event.target.closest("[data-logout]")) {
        event.preventDefault();
        window.PETiskoAPI.logout();
    }
});
