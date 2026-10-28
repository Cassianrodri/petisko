(function () {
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
