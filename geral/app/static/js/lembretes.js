const lembreteForm = document.getElementById("lembreteForm");
const lembretesFeedback = document.getElementById("lembretesFeedback");
const listaLembretes = document.getElementById("listaLembretes");
const lembreteTitulo = document.getElementById("lembreteTitulo");
const lembretePet = document.getElementById("lembretePet");
const lembreteData = document.getElementById("lembreteData");
const lembreteMensagem = document.getElementById("lembreteMensagem");
const lembreteSalvar = document.getElementById("lembreteSalvar");
const lembreteCancelarEdicao = document.getElementById("lembreteCancelarEdicao");
const lembreteFormTitulo = document.getElementById("lembreteFormTitulo");
let lembreteEditandoId = null;

function dataLocalParaInput(data) {
    const local = new Date(data.getTime() - data.getTimezoneOffset() * 60000);
    return local.toISOString().slice(0, 16);
}

function atualizarDataMinima() {
    lembreteData.min = dataLocalParaInput(new Date(Date.now() + 60000));
}

function formatarData(valor) {
    if (!valor) {
        return "Data não informada";
    }
    const data = new Date(valor.replace(" ", "T"));
    return Number.isNaN(data.getTime())
        ? "Data inválida"
        : data.toLocaleString("pt-BR", {
            dateStyle: "short",
            timeStyle: "short"
        });
}

function mostrarFeedback(mensagem, tipo = "success") {
    PETiskoAPI.showMessage(lembretesFeedback, mensagem, tipo);
}

function restaurarFormulario() {
    lembreteForm.reset();
    lembreteEditandoId = null;
    lembreteFormTitulo.textContent = "Criar lembrete";
    lembreteSalvar.textContent = "Criar lembrete";
    lembreteCancelarEdicao.hidden = true;
    atualizarDataMinima();
}

function iniciarEdicao(lembrete) {
    if (lembrete.lembrete_enviado) {
        return;
    }
    lembreteEditandoId = lembrete.id;
    lembreteTitulo.value = lembrete.titulo;
    lembretePet.value = lembrete.pet_id ? String(lembrete.pet_id) : "";
    lembreteData.value = lembrete.evento_em.replace(" ", "T").slice(0, 16);
    lembreteMensagem.value = lembrete.mensagem;
    lembreteFormTitulo.textContent = "Editar lembrete";
    lembreteSalvar.textContent = "Salvar alterações";
    lembreteCancelarEdicao.hidden = false;
    atualizarDataMinima();
    lembreteForm.scrollIntoView({ behavior: "smooth", block: "start" });
    lembreteTitulo.focus();
}

function renderizarLembretes(lembretes) {
    listaLembretes.replaceChildren();
    if (!lembretes.length) {
        const vazio = document.createElement("p");
        vazio.className = "text-muted";
        vazio.textContent = "Você ainda não criou lembretes.";
        listaLembretes.append(vazio);
        return;
    }

    lembretes.forEach((lembrete) => {
        const item = document.createElement("article");
        item.className = "reminder-card";
        item.setAttribute("role", "listitem");
        const titulo = document.createElement("h3");
        titulo.className = "h6 fw-bold";
        titulo.textContent = lembrete.titulo;
        const data = document.createElement("p");
        data.className = "mb-1";
        data.textContent = `Data: ${formatarData(lembrete.evento_em)}`;
        const pet = document.createElement("p");
        pet.className = "text-muted mb-1";
        pet.textContent = lembrete.pet_nome
            ? `Pet: ${lembrete.pet_nome}`
            : "Lembrete geral";
        const mensagem = document.createElement("p");
        mensagem.className = "mb-3";
        mensagem.textContent = lembrete.mensagem;
        const status = document.createElement("span");
        const dataLembrete = new Date(lembrete.evento_em.replace(" ", "T"));
        const foiEnviado = lembrete.lembrete_enviado;
        status.className = foiEnviado
            ? "badge text-bg-success me-2"
            : "badge text-bg-primary me-2";
        status.textContent = foiEnviado
            ? "Notificação enviada"
            : dataLembrete > new Date() ? "Agendado" : "Aguardando envio";
        const acoes = document.createElement("div");
        acoes.className = "d-flex flex-wrap align-items-center gap-2";
        acoes.append(status);

        const podeEditar = !lembrete.lembrete_enviado
            && dataLembrete > new Date();
        const editar = document.createElement("button");
        editar.type = "button";
        editar.className = "btn btn-outline-primary btn-sm";
        editar.textContent = "Editar";
        editar.disabled = !podeEditar;
        editar.addEventListener("click", () => iniciarEdicao(lembrete));

        const excluir = document.createElement("button");
        excluir.type = "button";
        excluir.className = "btn btn-outline-danger btn-sm";
        excluir.textContent = "Excluir";
        excluir.addEventListener("click", async () => {
            if (!window.confirm(`Excluir o lembrete "${lembrete.titulo}"?`)) {
                return;
            }
            excluir.disabled = true;
            try {
                await PETiskoAPI.request(
                    `/api/notificacoes/lembretes/${encodeURIComponent(lembrete.id)}`,
                    { method: "DELETE" }
                );
                if (lembreteEditandoId === lembrete.id) {
                    restaurarFormulario();
                }
                await carregarLembretes();
                mostrarFeedback("Lembrete excluído.");
            } catch (error) {
                mostrarFeedback(error.message, "danger");
            } finally {
                excluir.disabled = false;
            }
        });
        acoes.append(editar, excluir);
        item.append(titulo, data, pet, mensagem, acoes);
        listaLembretes.append(item);
    });
}

async function carregarLembretes() {
    try {
        const lembretes = await PETiskoAPI.request(
            "/api/notificacoes/lembretes"
        );
        renderizarLembretes(lembretes);
    } catch (error) {
        listaLembretes.textContent =
            `Não foi possível carregar os lembretes: ${error.message}`;
        throw error;
    }
}

async function carregarPets() {
    const pets = await PETiskoAPI.request("/api/pets");
    pets.forEach((pet) => {
        lembretePet.add(new Option(`${pet.nome} (${pet.especie})`, pet.id));
    });
}

lembreteForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    lembreteSalvar.disabled = true;
    const dados = {
        titulo: lembreteTitulo.value,
        mensagem: lembreteMensagem.value,
        pet_id: lembretePet.value ? Number(lembretePet.value) : null,
        evento_em: lembreteData.value
    };
    const editando = lembreteEditandoId !== null;
    const endpoint = editando
        ? `/api/notificacoes/lembretes/${encodeURIComponent(lembreteEditandoId)}`
        : "/api/notificacoes/lembretes";
    try {
        const resposta = await PETiskoAPI.request(endpoint, {
            method: editando ? "PUT" : "POST",
            body: JSON.stringify(dados)
        });
        restaurarFormulario();
        await carregarLembretes();
        mostrarFeedback(
            resposta.aviso_email
                || (editando
                    ? "Lembrete atualizado."
                    : "Lembrete criado e confirmação enviada."),
            resposta.aviso_email ? "warning" : "success"
        );
    } catch (error) {
        mostrarFeedback(error.message, "danger");
    } finally {
        lembreteSalvar.disabled = false;
    }
});

lembreteCancelarEdicao.addEventListener("click", restaurarFormulario);

async function iniciarPaginaLembretes() {
    if (!PETiskoAPI.hasAccessToken()) {
        lembreteForm.hidden = true;
        PETiskoAPI.showLoginRequired(
            lembretesFeedback,
            "Entre na sua conta para criar e gerenciar lembretes."
        );
        listaLembretes.textContent = "";
        return;
    }

    atualizarDataMinima();
    try {
        await Promise.all([carregarPets(), carregarLembretes()]);
    } catch (error) {
        mostrarFeedback(error.message, "danger");
    }
}

iniciarPaginaLembretes();
