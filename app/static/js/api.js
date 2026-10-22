window.PETiskoAPI = {
    async request(url, options = {}) {
        const headers = new Headers(options.headers || {});
        if (options.body && !headers.has("Content-Type")) {
            headers.set("Content-Type", "application/json");
        }

        const token = sessionStorage.getItem("access_token");
        if (token) {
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

    showMessage(element, message, type = "danger") {
        element.textContent = message;
        element.className = `alert alert-${type}`;
        element.hidden = false;
    }
};
