window.PETiskoLocation = {
    async buscarPorCep(valor) {
        const cep = valor.replace(/\D/g, "");
        if (cep.length !== 8) {
            throw new Error("Informe um CEP válido com 8 números.");
        }

        const respostaCep = await fetch(`https://viacep.com.br/ws/${cep}/json/`);
        if (!respostaCep.ok) {
            throw new Error("Não foi possível consultar o CEP.");
        }

        const endereco = await respostaCep.json();
        if (endereco.erro) {
            throw new Error("CEP não encontrado.");
        }

        const parametros = new URLSearchParams({
            format: "jsonv2",
            limit: "1",
            countrycodes: "br",
            postalcode: cep,
            city: endereco.localidade || "",
            state: endereco.uf || ""
        });
        const respostaMapa = await fetch(
            `https://nominatim.openstreetmap.org/search?${parametros}`
        );
        if (!respostaMapa.ok) {
            throw new Error("Não foi possível localizar o CEP no mapa.");
        }

        const resultados = await respostaMapa.json();
        if (!resultados.length) {
            throw new Error("CEP não encontrado no mapa. Tente outro CEP.");
        }

        return {
            cep,
            latitude: Number(resultados[0].lat),
            longitude: Number(resultados[0].lon)
        };
    }
};
