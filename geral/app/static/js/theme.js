(function () {
    const pathname = window.location.pathname;
    document.documentElement.dataset.layoutPage = pathname === "/"
        ? "index"
        : pathname.replace(/^\/|\.html$/g, "");

    function selectorFor(segments) {
        return `body > ${segments.map((segment) => {
            let selector = segment.tag;
            if (segment.id) {
                selector += `#${segment.id}`;
            } else {
                selector += segment.classes.map((name) => `.${name}`).join("");
                selector += `:nth-of-type(${segment.nth})`;
            }
            return selector;
        }).join(" > ")}`;
    }

    function applySavedTextOverrides() {
        const page = document.documentElement.dataset.layoutPage;
        const escapedPage = page.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        fetch("/static/css/layout-overrides.css")
            .then((response) => {
                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}`);
                }
                return response.text();
            })
            .then((stylesheet) => {
                const match = stylesheet.match(new RegExp(
                    `^/\\* layout-editor-data:${escapedPage}:([A-Za-z0-9_-]+) \\*/$`,
                    "m"
                ));
                if (!match) {
                    return;
                }
                const base64 = match[1].replace(/-/g, "+").replace(/_/g, "/");
                const bytes = Uint8Array.from(
                    atob(base64),
                    (character) => character.charCodeAt(0)
                );
                const items = JSON.parse(new TextDecoder().decode(bytes))
                    .filter((item) => typeof item.text === "string");
                if (!items.length) {
                    return;
                }

                const applyText = () => {
                    for (const item of items) {
                        const element = document.querySelector(
                            selectorFor(item.segments)
                        );
                        if (
                            !element
                            || element.childElementCount > 0
                            || element.textContent === item.text
                            || element.textContent !== item.originalText
                        ) {
                            continue;
                        }
                        element.textContent = item.text;
                    }
                };
                const observer = new MutationObserver(applyText);
                observer.observe(document.documentElement, {
                    childList: true,
                    subtree: true
                });
                applyText();
            })
            .catch((error) => {
                console.error("Não foi possível aplicar os textos salvos.", error);
            });
    }

    applySavedTextOverrides();

    const preferenceKey = "petisko_theme";
    const darkModeEnabled = localStorage.getItem(preferenceKey) === "dark";

    function aplicarTema(escuro) {
        document.documentElement.dataset.bsTheme = escuro ? "dark" : "light";
        localStorage.setItem(preferenceKey, escuro ? "dark" : "light");
    }

    aplicarTema(darkModeEnabled);

    document.addEventListener("DOMContentLoaded", () => {
        const controleTema = document.getElementById("modoTelaEscura");
        if (!controleTema) {
            return;
        }

        controleTema.checked = darkModeEnabled;
        controleTema.addEventListener("change", () => {
            aplicarTema(controleTema.checked);
        });
    });

    const searchablePages = [
        { title: "Página inicial", url: "/index.html", keywords: "inicio home feed principal" },
        { title: "Vacinas", url: "/vacinas.html", keywords: "vacina vacinas dose raiva v8 v10 calendario" },
        { title: "Consultas & exames", url: "/consultas.html", keywords: "consulta consultas exame exames médico veterinario" },
        { title: "Lembretes personalizados", url: "/lembretes.html", keywords: "lembrete lembretes personalizado medicamento remédio tarefa horário" },
        { title: "Meus pets", url: "/meuspets.html", keywords: "pet pets animais cadastro cachorro gato" },
        { title: "Prontuário do pet", url: "/prontuario.html", keywords: "prontuario historico medico consulta vacina alergia pet" },
        { title: "Pet shops perto de mim", url: "/mapa.html", keywords: "petshop pet shop mapa cep perto veterinaria loja" },
        { title: "Animais perdidos", url: "/animaisperdidos.html", keywords: "animal perdido desaparecido cachorro gato reencontro" },
        { title: "Dicas para tutores", url: "/dicas.html", keywords: "dicas tutores nutricao higiene banho vacinacao posse adoção adoacao" },
        { title: "Perfil", url: "/perfil.html", keywords: "perfil usuario conta dados editar" },
        { title: "Configurações", url: "/configuracoes.html", keywords: "configuracoes tema tela escura preferencias" },
        { title: "Suporte", url: "/suporte.html", keywords: "suporte ajuda contato mensagem atendimento" },
        { title: "Cadastro", url: "/cadastro.html", keywords: "cadastro criar conta novo usuario" },
    ];

    function normalizeSearchText(value) {
        return value
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .toLowerCase();
    }

    let dicasSearchIndexPromise;
    function loadDicasSearchIndex() {
        if (!dicasSearchIndexPromise) {
            dicasSearchIndexPromise = fetch("/static/data/dicas.json")
                .then((response) => {
                    if (!response.ok) {
                        throw new Error(`Falha ao carregar as dicas: ${response.status}`);
                    }
                    return response.json();
                })
                .then((dicas) => {
                    if (!Array.isArray(dicas)) {
                        throw new Error("A base de dicas possui um formato inválido.");
                    }
                    return dicas.map((dica) => {
                        const conteudo = new DOMParser()
                            .parseFromString(dica.conteudo, "text/html")
                            .body.textContent || "";
                        return {
                            ...dica,
                            searchableTitle: normalizeSearchText(dica.titulo),
                            searchableSummary: normalizeSearchText(dica.resumo),
                            searchableContent: normalizeSearchText(conteudo),
                        };
                    });
                })
                .catch((error) => {
                    dicasSearchIndexPromise = null;
                    throw error;
                });
        }
        return dicasSearchIndexPromise;
    }

    function initializeGlobalSearch() {
        const icons = Array.from(
            document.querySelectorAll("i.bi-search.fs-5")
        ).filter((icon) => (
            !icon.closest(".site-global-search")
            && !icon.closest(".input-group")
        ));

        if (!icons.length) {
            document.querySelectorAll("[data-page-shortcuts]").forEach((shortcuts) => {
                const icon = document.createElement("i");
                icon.className = "bi bi-search fs-5";
                icon.setAttribute("aria-hidden", "true");
                shortcuts.prepend(icon);
                icons.push(icon);
            });
        }

        icons.forEach((icon) => {
            if (icon.closest(".site-global-search") || icon.closest(".input-group")) {
                return;
            }

            const container = document.createElement("div");
            container.className = "site-global-search";

            const form = document.createElement("form");
            form.className = "site-search-form";
            form.setAttribute("role", "search");

            const input = document.createElement("input");
            input.className = "site-search-input";
            input.type = "search";
            input.placeholder = "Pesquisar no PETisko";
            input.setAttribute("aria-label", "Pesquisar no PETisko");

            const results = document.createElement("div");
            results.className = "site-search-results";
            results.hidden = true;

            form.append(input);
            container.append(form, results);
            icon.replaceWith(container);

            let searchRequestId = 0;
            async function searchPages(query) {
                const requestId = ++searchRequestId;
                const normalizedQuery = normalizeSearchText(query.trim());
                if (!normalizedQuery) {
                    results.hidden = true;
                    results.replaceChildren();
                    return;
                }

                const words = normalizedQuery.split(/\s+/).filter(Boolean);
                const pageMatches = searchablePages
                    .map((page) => {
                        const searchable = normalizeSearchText(
                            `${page.title} ${page.keywords}`
                        );
                        const score = words.reduce(
                            (total, word) => total + (searchable.includes(word) ? 1 : 0),
                            0
                        );
                        return {
                            ...page,
                            subtitle: page.url.replace("/", "").replace(".html", ""),
                            score,
                        };
                    })
                    .filter((page) => page.score > 0);

                let dicaMatches = [];
                let searchError = false;
                try {
                    const dicas = await loadDicasSearchIndex();
                    dicaMatches = dicas
                        .map((dica) => {
                            const score = words.reduce((total, word) => {
                                if (dica.searchableTitle.includes(word)) return total + 4;
                                if (dica.searchableSummary.includes(word)) return total + 2;
                                if (dica.searchableContent.includes(word)) return total + 1;
                                return total;
                            }, 0);
                            return {
                                title: dica.titulo,
                                url: `/dicas.html?dica=${encodeURIComponent(dica.id)}`,
                                subtitle: "Dica para tutores",
                                score,
                            };
                        })
                        .filter((dica) => dica.score > 0);
                } catch (error) {
                    console.error("Não foi possível pesquisar as dicas.", error);
                    searchError = true;
                }

                if (requestId !== searchRequestId) {
                    return;
                }

                const matches = [...pageMatches, ...dicaMatches]
                    .sort((a, b) => b.score - a.score || a.title.localeCompare(b.title))
                    .slice(0, 6);

                results.replaceChildren();
                if (!matches.length) {
                    const empty = document.createElement("div");
                    empty.className = "site-search-empty";
                    empty.textContent = searchError
                        ? "Não foi possível carregar as dicas. Tente novamente."
                        : "Nenhum resultado encontrado.";
                    results.append(empty);
                } else {
                    matches.forEach((match) => {
                        const link = document.createElement("a");
                        link.href = match.url;
                        const title = document.createElement("strong");
                        title.textContent = match.title;
                        const subtitle = document.createElement("small");
                        subtitle.textContent = match.subtitle;
                        link.append(title, subtitle);
                        results.append(link);
                    });
                    if (searchError) {
                        const errorMessage = document.createElement("div");
                        errorMessage.className = "site-search-empty";
                        errorMessage.textContent = "Não foi possível carregar as dicas. Tente novamente.";
                        results.append(errorMessage);
                    }
                }
                results.hidden = false;
            }

            input.addEventListener("input", () => searchPages(input.value));
            input.addEventListener("focus", () => {
                if (input.value.trim()) {
                    searchPages(input.value);
                }
            });
            form.addEventListener("submit", (event) => {
                event.preventDefault();
                const firstResult = results.querySelector("a");
                if (firstResult) {
                    window.location.href = firstResult.href;
                }
            });
        });

        document.addEventListener("click", (event) => {
            document.querySelectorAll(".site-search-results").forEach((results) => {
                if (!results.parentElement.contains(event.target)) {
                    results.hidden = true;
                }
            });
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initializeGlobalSearch);
    } else {
        initializeGlobalSearch();
    }

    function initializeNotificationCenter() {
        const lista = document.getElementById("notificationsList");
        const badge = document.getElementById("notificationUnreadCount");
        const marcarTodas = document.getElementById("markNotificationsRead");
        const fechar = document.querySelector("[data-notification-close]");
        const abrir = document.querySelector('[aria-label="Notificações"]');
        if (!lista || !badge || !marcarTodas || !window.PETiskoAPI) {
            return;
        }

        function exibirEstado(mensagem, icone = "bi-bell-slash") {
            const estado = document.createElement("div");
            estado.className = "text-center py-4 px-3 text-muted";
            const simbolo = document.createElement("i");
            simbolo.className = `${icone} fs-3 d-block mb-2`;
            const texto = document.createElement("small");
            texto.textContent = mensagem;
            estado.append(simbolo, texto);
            lista.replaceChildren(estado);
        }

        function atualizarBadge(total) {
            badge.textContent = total > 99 ? "99+" : String(total);
            badge.hidden = total < 1;
        }

        function dataFormatada(valor) {
            if (!valor) {
                return "";
            }
            const data = new Date(valor.replace(" ", "T"));
            return Number.isNaN(data.getTime())
                ? ""
                : data.toLocaleString("pt-BR", {
                    dateStyle: "short",
                    timeStyle: "short"
                });
        }

        function renderizar(data) {
            const notificacoes = data.notificacoes || [];
            atualizarBadge(data.nao_lidas || 0);
            if (!notificacoes.length) {
                exibirEstado("Nenhuma notificação no momento.");
                return;
            }

            lista.replaceChildren();
            notificacoes.forEach((notificacao) => {
                const item = document.createElement("button");
                item.type = "button";
                item.className = "notification-item";
                item.classList.toggle("unread", !notificacao.lida);
                item.setAttribute(
                    "aria-label",
                    `${notificacao.titulo}. ${notificacao.mensagem}`
                );

                const titulo = document.createElement("strong");
                titulo.textContent = notificacao.titulo;
                const mensagem = document.createElement("span");
                mensagem.textContent = notificacao.mensagem;
                const data = document.createElement("small");
                data.textContent = dataFormatada(notificacao.criado_em);
                item.append(titulo, mensagem, data);
                item.addEventListener("click", async () => {
                    if (notificacao.lida) {
                        return;
                    }
                    item.disabled = true;
                    try {
                        await window.PETiskoAPI.request(
                            `/api/notificacoes/${notificacao.id}/lida`,
                            { method: "POST" }
                        );
                        notificacao.lida = true;
                        item.classList.remove("unread");
                        const count = Number.parseInt(badge.textContent, 10) || 0;
                        atualizarBadge(Math.max(0, count - 1));
                    } catch (error) {
                        console.error("Não foi possível marcar a notificação como lida.", error);
                        item.disabled = false;
                    }
                });
                lista.append(item);
            });
        }

        async function carregarNotificacoes() {
            if (!window.PETiskoAPI.hasAccessToken()) {
                atualizarBadge(0);
                exibirEstado("Entre na sua conta para ver as notificações.");
                return;
            }
            try {
                renderizar(await window.PETiskoAPI.request("/api/notificacoes"));
            } catch (error) {
                exibirEstado("Não foi possível carregar as notificações.", "bi-exclamation-circle");
                console.error("Falha ao carregar notificações.", error);
            }
        }

        marcarTodas.addEventListener("click", async () => {
            try {
                await window.PETiskoAPI.request("/api/notificacoes/lidas", {
                    method: "POST"
                });
                await carregarNotificacoes();
            } catch (error) {
                console.error("Não foi possível marcar as notificações como lidas.", error);
            }
        });

        abrir?.addEventListener("click", carregarNotificacoes);
        fechar?.addEventListener("click", () => {
            const dropdown = document.querySelector(
                '[aria-label="Notificações"]'
            );
            if (dropdown && window.bootstrap) {
                window.bootstrap.Dropdown.getOrCreateInstance(dropdown).hide();
            }
        });

        carregarNotificacoes();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initializeNotificationCenter);
    } else {
        initializeNotificationCenter();
    }
})();
