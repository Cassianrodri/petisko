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
})();
