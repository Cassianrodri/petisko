(function () {
    const dias = [
        { nome: "Domingo", chave: "domingo" },
        { nome: "Segunda-feira", chave: "segunda-feira" },
        { nome: "Terça-feira", chave: "terca-feira" },
        { nome: "Quarta-feira", chave: "quarta-feira" },
        { nome: "Quinta-feira", chave: "quinta-feira" },
        { nome: "Sexta-feira", chave: "sexta-feira" },
        { nome: "Sábado", chave: "sabado" }
    ];

    function normalizar(valor) {
        return valor
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .toLowerCase();
    }

    function lerHorario(horario) {
        const resultado = new Map();
        let invalido = false;
        if (typeof horario !== "string") {
            return { horarios: resultado, invalido };
        }

        horario.split(";").forEach((grupo) => {
            const separador = grupo.indexOf(":");
            if (separador < 0) {
                invalido = true;
                return;
            }
            const chave = normalizar(grupo.slice(0, separador).trim());
            const dia = dias.find((item) => item.chave === chave);
            if (!dia) {
                invalido = true;
                return;
            }

            const valor = grupo.slice(separador + 1).trim();
            if (/^fechado$/i.test(valor)) {
                resultado.set(dia.chave, { status: "fechado" });
                return;
            }

            const intervalo = valor.match(
                /^(\d{2}:\d{2})\s*[-–—]\s*(\d{2}:\d{2})$/
            );
            if (intervalo) {
                resultado.set(dia.chave, {
                    status: "aberto",
                    abertura: intervalo[1],
                    fechamento: intervalo[2]
                });
            } else {
                invalido = true;
            }
        });
        return { horarios: resultado, invalido };
    }

    function criar(container, horarioInicial = null) {
        const horarioLido = lerHorario(horarioInicial);
        const horariosIniciais = horarioLido.horarios;
        const linhas = new Map();
        container.replaceChildren();

        const cabecalho = document.createElement("div");
        cabecalho.className = "row g-2 mb-2 small text-muted d-none d-md-flex";
        cabecalho.innerHTML = `
            <div class="col-md-3">Dia</div>
            <div class="col-md-3">Atendimento</div>
            <div class="col-md-3">Abre</div>
            <div class="col-md-3">Fecha</div>
        `;
        container.append(cabecalho);

        dias.forEach((dia) => {
            const linha = document.createElement("div");
            linha.className = "row g-2 align-items-center mb-2";

            const nome = document.createElement("div");
            nome.className = "col-4 col-md-3 fw-semibold";
            nome.textContent = dia.nome;

            const atendimento = document.createElement("div");
            atendimento.className = "col-8 col-md-3";
            const selecao = document.createElement("select");
            selecao.className = "form-select form-select-sm";
            selecao.setAttribute("aria-label", `Atendimento de ${dia.nome}`);
            [
                ["", "Não informado"],
                ["aberto", "Aberto"],
                ["fechado", "Fechado"]
            ].forEach(([valor, texto]) => {
                const opcao = document.createElement("option");
                opcao.value = valor;
                opcao.textContent = texto;
                selecao.append(opcao);
            });

            const inicial = horariosIniciais.get(dia.chave);
            if (inicial) selecao.value = inicial.status;

            const abertura = document.createElement("input");
            abertura.className = "form-control form-control-sm";
            abertura.type = "time";
            abertura.step = "60";
            abertura.setAttribute("aria-label", `Horário de abertura de ${dia.nome}`);

            const fechamento = document.createElement("input");
            fechamento.className = "form-control form-control-sm";
            fechamento.type = "time";
            fechamento.step = "60";
            fechamento.setAttribute("aria-label", `Horário de fechamento de ${dia.nome}`);

            if (inicial && inicial.status === "aberto") {
                abertura.value = inicial.abertura;
                fechamento.value = inicial.fechamento;
            }

            const grupoAbertura = document.createElement("div");
            grupoAbertura.className = "col-6 col-md-3";
            const rotuloAbertura = document.createElement("span");
            rotuloAbertura.className = "small text-muted d-md-none";
            rotuloAbertura.textContent = "Abre";
            grupoAbertura.append(abertura);
            grupoAbertura.prepend(rotuloAbertura);
            const grupoFechamento = document.createElement("div");
            grupoFechamento.className = "col-6 col-md-3";
            const rotuloFechamento = document.createElement("span");
            rotuloFechamento.className = "small text-muted d-md-none";
            rotuloFechamento.textContent = "Fecha";
            grupoFechamento.append(fechamento);
            grupoFechamento.prepend(rotuloFechamento);

            function atualizarCampos() {
                const desabilitado = selecao.value !== "aberto";
                abertura.disabled = desabilitado;
                fechamento.disabled = desabilitado;
            }
            selecao.addEventListener("change", atualizarCampos);
            atualizarCampos();

            atendimento.append(selecao);
            linha.append(nome, atendimento, grupoAbertura, grupoFechamento);
            container.append(linha);
            linhas.set(dia.chave, { dia, selecao, abertura, fechamento });
        });

        if (horarioInicial && horarioLido.invalido) {
            const aviso = document.createElement("small");
            aviso.className = "form-text text-warning-emphasis d-block mt-2";
            aviso.textContent =
                "O horário antigo não pôde ser convertido. Selecione os dias e horários novamente.";
            container.append(aviso);
        }

        return {
            obterValor() {
                const grupos = [];
                linhas.forEach(({ dia, selecao, abertura, fechamento }) => {
                    if (!selecao.value) return;
                    if (selecao.value === "fechado") {
                        grupos.push(`${dia.nome}: fechado`);
                        return;
                    }
                    if (!abertura.value || !fechamento.value) {
                        throw new Error(
                            `Informe a abertura e o fechamento de ${dia.nome}.`
                        );
                    }
                    if (abertura.value === fechamento.value) {
                        throw new Error(
                            `Os horários de ${dia.nome} não podem ser iguais.`
                        );
                    }
                    grupos.push(
                        `${dia.nome}: ${abertura.value}-${fechamento.value}`
                    );
                });
                return grupos.length ? grupos.join("; ") : null;
            }
        };
    }

    window.PETiskoHoursEditor = { criar };
})();
