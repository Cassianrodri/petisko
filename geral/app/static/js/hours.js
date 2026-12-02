window.PETiskoHours = {
    status(horario, agora = new Date()) {
        if (typeof horario !== "string" || !horario.trim()) {
            return "desconhecido";
        }

        const normalizado = horario
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .toLowerCase()
            .replace(/[–—]/g, "-");
        const dias = [
            { nome: "domingo", dia: 0 },
            { nome: "dom", dia: 0 },
            { nome: "segunda-feira", dia: 1 },
            { nome: "segunda", dia: 1 },
            { nome: "seg", dia: 1 },
            { nome: "terca-feira", dia: 2 },
            { nome: "terca", dia: 2 },
            { nome: "ter", dia: 2 },
            { nome: "quarta-feira", dia: 3 },
            { nome: "quarta", dia: 3 },
            { nome: "qua", dia: 3 },
            { nome: "quinta-feira", dia: 4 },
            { nome: "quinta", dia: 4 },
            { nome: "qui", dia: 4 },
            { nome: "sexta-feira", dia: 5 },
            { nome: "sexta", dia: 5 },
            { nome: "sex", dia: 5 },
            { nome: "sabado", dia: 6 },
            { nome: "sab", dia: 6 }
        ];
        const regexDia = new RegExp(
            `\\b(${dias.map((item) => item.nome).join("|")})\\b`,
            "g"
        );
        const obterDia = (nome) => {
            const dia = dias.find((item) => item.nome === nome);
            return dia ? dia.dia : null;
        };
        const horariosPorDia = Array(7).fill(null);
        let possuiHorario = false;

        normalizado.split(/[;\n]+/).forEach((grupo) => {
            const intervaloDias = grupo.match(
                /\b(domingo|dom|segunda-feira|segunda|seg|terca-feira|terca|ter|quarta-feira|quarta|qua|quinta-feira|quinta|qui|sexta-feira|sexta|sex|sabado|sab)\b\s*(?:a|ate|-)\s*\b(domingo|dom|segunda-feira|segunda|seg|terca-feira|terca|ter|quarta-feira|quarta|qua|quinta-feira|quinta|qui|sexta-feira|sexta|sex|sabado|sab)\b/
            );
            let diasDoGrupo = [];
            if (/\btodos os dias\b|\bdiariamente\b/.test(grupo)) {
                diasDoGrupo = [0, 1, 2, 3, 4, 5, 6];
            } else if (intervaloDias) {
                const inicio = obterDia(intervaloDias[1]);
                const fim = obterDia(intervaloDias[2]);
                for (let dia = inicio; ; dia = (dia + 1) % 7) {
                    diasDoGrupo.push(dia);
                    if (dia === fim) break;
                }
            } else {
                diasDoGrupo = [...grupo.matchAll(regexDia)]
                    .map((resultado) => obterDia(resultado[1]));
            }

            if (diasDoGrupo.length === 0) return;

            const fechado = /\bfechado\b|\bfechada\b|\bnao abre\b|\bnao funciona\b/.test(grupo);
            const intervalos = [];
            if (/\b24\s*(?:h|horas)\b/.test(grupo)) {
                intervalos.push({ inicio: 0, fim: 1440 });
            } else if (!fechado) {
                const regexHorario =
                    /(\d{1,2})(?::(\d{2})|h(\d{2})?)?\s*(?:as?|ate|-)\s*(\d{1,2})(?::(\d{2})|h(\d{2})?)?/g;
                for (const resultado of grupo.matchAll(regexHorario)) {
                    const horaInicio = Number(resultado[1]);
                    const minutoInicio = Number(resultado[2] || resultado[3] || 0);
                    const horaFim = Number(resultado[4]);
                    const minutoFim = Number(resultado[5] || resultado[6] || 0);
                    const inicio = horaInicio * 60 + minutoInicio;
                    const fim = horaFim * 60 + minutoFim;
                    const horarioValido = horaInicio < 24
                        && horaFim <= 24
                        && minutoInicio < 60
                        && minutoFim < 60
                        && (horaFim < 24 || minutoFim === 0)
                        && inicio !== fim;
                    if (horarioValido) intervalos.push({ inicio, fim });
                }
            }

            if (!fechado && intervalos.length === 0) return;
            possuiHorario = true;
            diasDoGrupo.forEach((dia) => {
                horariosPorDia[dia] = fechado ? [] : intervalos;
            });
        });

        if (!possuiHorario) return "desconhecido";

        const diaAtual = agora.getDay();
        const minutoAtual = agora.getHours() * 60 + agora.getMinutes();
        const abertoNoDia = (horarios, minuto) => horarios.some((intervalo) =>
            intervalo.fim > intervalo.inicio
                ? minuto >= intervalo.inicio && minuto < intervalo.fim
                : minuto >= intervalo.inicio
        );
        const horariosHoje = horariosPorDia[diaAtual];
        if (horariosHoje && abertoNoDia(horariosHoje, minutoAtual)) {
            return "aberto";
        }

        const diaAnterior = (diaAtual + 6) % 7;
        const horariosOntem = horariosPorDia[diaAnterior] || [];
        const abertoAposMeiaNoite = horariosOntem.some(
            (intervalo) => intervalo.fim <= intervalo.inicio
                && minutoAtual < intervalo.fim
        );
        if (abertoAposMeiaNoite) return "aberto";
        return horariosPorDia[diaAtual] === null ? "desconhecido" : "fechado";
    }
};
