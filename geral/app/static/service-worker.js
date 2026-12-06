self.addEventListener("push", (event) => {
    let dados = {};
    if (event.data) {
        try {
            dados = event.data.json();
        } catch (_error) {
            dados = { body: event.data.text() };
        }
    }

    const titulo = dados.title || "PETisko";
    event.waitUntil(self.registration.showNotification(titulo, {
        body: dados.body || "Você tem uma nova notificação.",
        icon: "/static/images/logo-petisko.png",
        data: { url: dados.url || "/index.html" },
    }));
});

self.addEventListener("notificationclick", (event) => {
    event.notification.close();
    const caminho = event.notification.data.url;
    const destino = new URL(
        caminho && caminho.startsWith("/") && !caminho.startsWith("//")
            ? caminho
            : "/index.html",
        self.location.origin,
    );
    event.waitUntil(
        self.clients.matchAll({ type: "window", includeUncontrolled: true })
            .then((janelas) => {
                for (const janela of janelas) {
                    if (new URL(janela.url).origin === self.location.origin) {
                        return janela.navigate(destino.href).then(() => janela.focus());
                    }
                }
                return self.clients.openWindow(destino.href);
            }),
    );
});
