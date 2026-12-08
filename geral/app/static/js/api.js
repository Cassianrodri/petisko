let tokenRefreshEmAndamento;

async function atualizarAccessToken() {
    const armazenamento = localStorage.getItem("refresh_token")
        ? localStorage
        : sessionStorage;
    const refreshToken = armazenamento.getItem("refresh_token");
    if (!refreshToken) return null;

    if (!tokenRefreshEmAndamento) {
        tokenRefreshEmAndamento = (async () => {
            const response = await fetch("/api/auth/refresh", {
                method: "POST",
                headers: {
                    Authorization: `Bearer ${refreshToken}`
                }
            });
            const data = await response.json().catch(() => ({}));
            if (!response.ok || !data.access_token) {
                if (response.status === 401 || response.status === 422) {
                    window.PETiskoAPI.logout(false);
                    throw new Error("Sua sessão expirou. Entre novamente.");
                }
                throw new Error(
                    data.erro || data.msg || "Não foi possível renovar sua sessão."
                );
            }
            armazenamento.setItem("access_token", data.access_token);
            return data.access_token;
        })().finally(() => {
            tokenRefreshEmAndamento = null;
        });
    }

    return tokenRefreshEmAndamento;
}

async function enviarRequisicao(url, options, podeRenovar = true) {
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
        headers.set("Authorization", `Bearer ${token}`);
    }

    const response = await fetch(url, { ...options, headers });
    const data = await response.json().catch(() => ({}));

    if (
        response.status === 401
        && podeRenovar
        && data.msg === "Token has expired"
    ) {
        const novoToken = await atualizarAccessToken();
        if (novoToken) {
            return enviarRequisicao(url, options, false);
        }
        window.PETiskoAPI.logout(false);
        throw new Error("Sua sessão expirou. Entre novamente.");
    }

    if (!response.ok) {
        const error = new Error(data.erro || data.msg || "Não foi possível concluir a solicitação.");
        error.status = response.status;
        throw error;
    }

    return data;
}

async function enviarBlob(url, options, podeRenovar = true) {
    const headers = new Headers(options.headers || {});
    const token = localStorage.getItem("access_token")
        || sessionStorage.getItem("access_token");
    if (token) {
        headers.set("Authorization", `Bearer ${token}`);
    }

    const response = await fetch(url, { ...options, headers });
    if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        if (
            response.status === 401
            && podeRenovar
            && data.msg === "Token has expired"
        ) {
            const novoToken = await atualizarAccessToken();
            if (novoToken) {
                return enviarBlob(url, options, false);
            }
            window.PETiskoAPI.logout(false);
            throw new Error("Sua sessão expirou. Entre novamente.");
        }
        const error = new Error(
            data.erro || data.msg || "Não foi possível carregar a foto."
        );
        error.status = response.status;
        throw error;
    }

    return response.blob();
}

window.PETiskoAPI = {
    hasAccessToken() {
        return Boolean(
            localStorage.getItem("access_token")
            || sessionStorage.getItem("access_token")
        );
    },

    request(url, options = {}) {
        return enviarRequisicao(url, options);
    },

    requestBlob(url, options = {}) {
        return enviarBlob(url, options);
    },

    async share(content) {
        if (typeof navigator.share === "function") {
            try {
                await navigator.share(content);
                return "shared";
            } catch (error) {
                if (error.name === "AbortError") {
                    return "cancelled";
                }
            }
        }

        if (navigator.clipboard?.writeText) {
            try {
                await navigator.clipboard.writeText(content.url);
                return "copied";
            } catch (_error) {
                if (typeof document.execCommand !== "function") {
                    throw new Error("Não foi possível copiar o link.");
                }
            }
        }

        const campoCopia = document.createElement("textarea");
        campoCopia.value = content.url;
        campoCopia.setAttribute("readonly", "");
        campoCopia.style.position = "fixed";
        campoCopia.style.opacity = "0";
        document.body.append(campoCopia);
        campoCopia.select();
        let copiado;
        try {
            copiado = document.execCommand("copy");
        } finally {
            campoCopia.remove();
        }
        if (!copiado) {
            throw new Error("Não foi possível copiar o link.");
        }
        return "copied";
    },

    logout(redirecionar = true) {
        localStorage.removeItem("access_token");
        localStorage.removeItem("refresh_token");
        localStorage.removeItem("usuario");
        sessionStorage.removeItem("access_token");
        sessionStorage.removeItem("refresh_token");
        sessionStorage.removeItem("usuario");
        if (redirecionar) {
            window.location.assign("/login.html");
        }
    },

    showMessage(element, message, type = "danger") {
        element.textContent = message;
        element.className = `alert alert-${type}`;
        element.hidden = false;
    },

    showLoginRequired(element, message) {
        this.showMessage(element, message, "info");
        const link = document.createElement("a");
        link.href = "/login.html";
        link.className = "alert-link ms-1";
        link.textContent = "Entre na sua conta.";
        element.append(link);
    }
};

const logoutLinks = document.querySelectorAll("[data-logout]");
const hasSavedToken = localStorage.getItem("access_token")
    || sessionStorage.getItem("access_token")
    || localStorage.getItem("refresh_token")
    || sessionStorage.getItem("refresh_token");

logoutLinks.forEach((link) => {
    link.hidden = !hasSavedToken;
});

const adminDenunciasLink = document.querySelector("[data-admin-denuncias]");
if (adminDenunciasLink && hasSavedToken) {
    window.PETiskoAPI.request("/api/auth/perfil")
        .then((usuario) => {
            adminDenunciasLink.hidden = usuario.tipo !== "admin";
        })
        .catch((error) => {
            if (error.status !== 401 && error.status !== 403) {
                console.error("Não foi possível verificar o acesso administrativo.", error);
            }
        });
}

document.addEventListener("click", (event) => {
    if (!(event.target instanceof Element)) {
        return;
    }

    if (event.target.closest("[data-logout]")) {
        event.preventDefault();
        window.PETiskoAPI.logout();
    }
});
