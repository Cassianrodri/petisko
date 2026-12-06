(function () {
    const form = document.getElementById("configuracoesForm");
    const feedback = document.getElementById("configuracoesFeedback");
    const botaoSalvar = document.getElementById("configuracoesSalvar");
    const prefEmail = document.getElementById("prefEmail");
    const prefPush = document.getElementById("prefPush");
    const prefWhatsapp = document.getElementById("prefWhatsapp");
    const novaSenha = document.getElementById("novaSenha");
    const confirmaSenha = document.getElementById("confirmaSenha");
    let canaisDisponiveis = {};
    let carregado = false;
    let pushSalvo = false;

    function atualizarCanal(input, disponivel, elementoStatus, mensagem) {
        input.disabled = !disponivel && !input.checked;
        elementoStatus.textContent = disponivel
            ? ""
            : mensagem;
    }

    function chavePublicaParaBytes(chave) {
        const base64 = chave
            .replace(/-/g, "+")
            .replace(/_/g, "/")
            .padEnd(Math.ceil(chave.length / 4) * 4, "=");
        const binario = atob(base64);
        const bytes = new Uint8Array(binario.length);
        for (let i = 0; i < binario.length; i += 1) {
            bytes[i] = binario.charCodeAt(i);
        }
        return bytes;
    }

    function suportePushDisponivel() {
        return window.isSecureContext
            && "serviceWorker" in navigator
            && "PushManager" in window
            && "Notification" in window;
    }

    async function criarInscricaoPush() {
        if (!suportePushDisponivel()) {
            throw new Error("Este navegador não oferece suporte a notificações Push.");
        }
        if (Notification.permission === "denied") {
            throw new Error("Permita notificações do PETisko nas configurações do navegador.");
        }
        if (Notification.permission !== "granted") {
            const permissao = await Notification.requestPermission();
            if (permissao !== "granted") {
                throw new Error("A permissão para notificações Push não foi concedida.");
            }
        }

        const registro = await navigator.serviceWorker.register("/service-worker.js");
        let inscricao = await registro.pushManager.getSubscription();
        const novaInscricao = !inscricao;
        if (!inscricao) {
            const dadosChave = await PETiskoAPI.request(
                "/api/notificacoes/push/chave-publica"
            );
            inscricao = await registro.pushManager.subscribe({
                userVisibleOnly: true,
                applicationServerKey: chavePublicaParaBytes(
                    dadosChave.chave_publica
                ),
            });
        }

        await PETiskoAPI.request("/api/notificacoes/push/inscricoes", {
            method: "POST",
            body: JSON.stringify(inscricao),
        });
        return { inscricao, novaInscricao };
    }

    async function removerInscricaoPush() {
        if (!("serviceWorker" in navigator)) {
            return;
        }
        const registro = await navigator.serviceWorker.getRegistration("/");
        if (!registro) {
            return;
        }
        const inscricao = await registro.pushManager.getSubscription();
        if (!inscricao) {
            return;
        }
        await PETiskoAPI.request("/api/notificacoes/push/inscricoes", {
            method: "DELETE",
            body: JSON.stringify({ endpoint: inscricao.endpoint }),
        });
        await inscricao.unsubscribe();
    }

    function preencherConfiguracoes(usuario) {
        if (usuario.tipo === "admin") {
            form.querySelectorAll("input, button").forEach((campo) => {
                campo.disabled = true;
            });
            PETiskoAPI.showMessage(
                feedback,
                "As configurações de conta estão disponíveis apenas para tutores.",
                "info",
            );
            carregado = true;
            return;
        }

        document.getElementById("configNome").value = usuario.nome || "";
        document.getElementById("configEmail").value = usuario.email || "";
        document.getElementById("configTel").value = usuario.telefone || "";
        document.getElementById("configCidade").value = usuario.cidade || "";

        prefEmail.checked = usuario.preferencias.email;
        prefPush.checked = usuario.preferencias.push;
        prefWhatsapp.checked = usuario.preferencias.whatsapp;
        pushSalvo = usuario.preferencias.push;
        canaisDisponiveis = usuario.canais_disponiveis;

        atualizarCanal(
            prefEmail,
            canaisDisponiveis.email,
            document.getElementById("prefEmailStatus"),
            "Configure o SMTP para ativar o envio de e-mails.",
        );
        const pushDisponivel =
            canaisDisponiveis.push && suportePushDisponivel();
        atualizarCanal(
            prefPush,
            pushDisponivel,
            document.getElementById("prefPushStatus"),
            canaisDisponiveis.push
                ? "Este navegador não suporta Push ou não está em uma conexão segura."
                : "Configure as chaves VAPID para ativar Push.",
        );
        atualizarCanal(
            prefWhatsapp,
            canaisDisponiveis.whatsapp,
            document.getElementById("prefWhatsappStatus"),
            "Configure a Meta WhatsApp Cloud API para ativar este canal.",
        );

        form.querySelectorAll("input, button").forEach((campo) => {
            if (campo !== prefEmail && campo !== prefPush && campo !== prefWhatsapp) {
                campo.disabled = false;
            }
        });
        botaoSalvar.disabled = false;
        carregado = true;
    }

    async function carregarConfiguracoes() {
        if (!PETiskoAPI.hasAccessToken()) {
            form.querySelectorAll("input, button").forEach((campo) => {
                campo.disabled = true;
            });
            PETiskoAPI.showLoginRequired(
                feedback,
                "Entre na sua conta para gerenciar estas configurações.",
            );
            return;
        }

        botaoSalvar.disabled = true;
        try {
            const usuario = await PETiskoAPI.request("/api/auth/perfil");
            preencherConfiguracoes(usuario);
        } catch (error) {
            PETiskoAPI.showMessage(feedback, error.message);
            form.querySelectorAll("input, button").forEach((campo) => {
                campo.disabled = true;
            });
        }
    }

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (!carregado || botaoSalvar.disabled) {
            return;
        }

        const senhaAtual = document.getElementById("senhaAtual").value;
        const novaSenhaValor = novaSenha.value;
        let inscricaoCriada;
        let configuracoesSalvas = false;
        botaoSalvar.disabled = true;

        try {
            if (novaSenhaValor && novaSenhaValor !== confirmaSenha.value) {
                throw new Error("A confirmação da nova senha não corresponde.");
            }
            if (!novaSenhaValor && (senhaAtual || confirmaSenha.value)) {
                throw new Error("Preencha os três campos para alterar a senha.");
            }

            if (prefPush.checked) {
                const resultadoPush = await criarInscricaoPush();
                if (resultadoPush.novaInscricao) {
                    inscricaoCriada = resultadoPush.inscricao;
                }
            }

            const resultado = await PETiskoAPI.request("/api/auth/configuracoes", {
                method: "PUT",
                body: JSON.stringify({
                    nome: document.getElementById("configNome").value,
                    email: document.getElementById("configEmail").value,
                    telefone: document.getElementById("configTel").value || null,
                    cidade: document.getElementById("configCidade").value || null,
                    pref_email: prefEmail.checked,
                    pref_push: prefPush.checked,
                    pref_whatsapp: prefWhatsapp.checked,
                    senha_atual: senhaAtual || null,
                    nova_senha: novaSenhaValor || null,
                }),
            });
            configuracoesSalvas = true;
            if (!prefPush.checked) {
                await removerInscricaoPush();
            }
            preencherConfiguracoes(resultado.usuario);
            novaSenha.value = "";
            confirmaSenha.value = "";
            document.getElementById("senhaAtual").value = "";
            PETiskoAPI.showMessage(
                feedback,
                resultado.mensagem,
                "success",
            );
        } catch (error) {
            if (!configuracoesSalvas && inscricaoCriada) {
                try {
                    await PETiskoAPI.request(
                        "/api/notificacoes/push/inscricoes",
                        {
                            method: "DELETE",
                            body: JSON.stringify({
                                endpoint: inscricaoCriada.endpoint,
                            }),
                        },
                    );
                    await inscricaoCriada.unsubscribe();
                } catch (erroLimpeza) {
                    console.error(
                        "Não foi possível remover a inscrição Push temporária.",
                        erroLimpeza,
                    );
                }
            }
            PETiskoAPI.showMessage(
                feedback,
                configuracoesSalvas
                    ? `${error.message} As demais configurações já foram salvas.`
                    : error.message,
            );
            if (!configuracoesSalvas && !pushSalvo && prefPush.checked) {
                prefPush.checked = false;
            }
        } finally {
            if (carregado) {
                botaoSalvar.disabled = false;
            }
        }
    });

    document.addEventListener("DOMContentLoaded", carregarConfiguracoes);
})();
