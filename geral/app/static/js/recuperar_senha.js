document.addEventListener("DOMContentLoaded", () => {
    const solicitarForm = document.getElementById("solicitarRecuperacaoForm");
    const redefinirForm = document.getElementById("redefinirSenhaForm");
    const feedback = document.getElementById("recuperacaoFeedback");
    const solicitarBotao = document.getElementById("solicitarRecuperacaoBotao");
    const redefinirBotao = document.getElementById("redefinirSenhaBotao");
    const solicitarOutroLink = document.getElementById("solicitarOutroLink");
    const voltarLoginLink = document.getElementById("voltarLoginLink");
    const token = new URLSearchParams(window.location.hash.slice(1)).get("token");

    if (token) {
        document.getElementById("tokenRecuperacao").value = token;
        solicitarForm.hidden = true;
        redefinirForm.hidden = false;
        window.history.replaceState(
            null,
            "",
            window.location.pathname + window.location.search,
        );
    }

    solicitarForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        solicitarBotao.disabled = true;
        feedback.hidden = true;

        try {
            const resultado = await PETiskoAPI.request(
                "/api/auth/recuperar-senha",
                {
                    method: "POST",
                    body: JSON.stringify({
                        email: document.getElementById("emailRecuperacao").value,
                    }),
                },
            );
            PETiskoAPI.showMessage(feedback, resultado.mensagem, "success");
        } catch (error) {
            PETiskoAPI.showMessage(feedback, error.message);
        } finally {
            solicitarBotao.disabled = false;
        }
    });

    redefinirForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const novaSenha = document.getElementById("novaSenhaRecuperacao").value;
        const confirmarSenha = document.getElementById("confirmarSenhaRecuperacao").value;
        if (novaSenha !== confirmarSenha) {
            PETiskoAPI.showMessage(feedback, "As senhas informadas não correspondem.");
            return;
        }

        redefinirBotao.disabled = true;
        feedback.hidden = true;
        try {
            const resultado = await PETiskoAPI.request(
                "/api/auth/redefinir-senha",
                {
                    method: "POST",
                    body: JSON.stringify({
                        token: document.getElementById("tokenRecuperacao").value,
                        nova_senha: novaSenha,
                    }),
                },
            );
            redefinirForm.hidden = true;
            solicitarOutroLink.hidden = true;
            voltarLoginLink.classList.remove("ms-auto");
            PETiskoAPI.showMessage(feedback, resultado.mensagem, "success");
        } catch (error) {
            PETiskoAPI.showMessage(feedback, error.message);
            if (error.status === 400) {
                solicitarOutroLink.hidden = false;
            }
        } finally {
            redefinirBotao.disabled = false;
        }
    });

    solicitarOutroLink.addEventListener("click", (event) => {
        event.preventDefault();
        redefinirForm.hidden = true;
        solicitarForm.hidden = false;
        solicitarOutroLink.hidden = true;
        feedback.hidden = true;
    });
});
