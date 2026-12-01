window.PETiskoLocation = {
    async buscarPorEndereco(endereco) {
        if (!endereco || typeof endereco !== "object") {
            throw new Error("Informe o endereço para localizar o ponto.");
        }
        const campos = {
            format: "jsonv2",
            limit: "1",
            countrycodes: "br"
        };
        const rua = endereco.endereco || endereco.logradouro;
        const street = rua
            ? [endereco.numero, rua].filter(Boolean).map(String).join(" ")
            : "";
        if (street) campos.street = street;
        if (endereco.cidade || endereco.city) {
            campos.city = endereco.cidade || endereco.city;
        }
        if (endereco.estado || endereco.state) {
            campos.state = endereco.estado || endereco.state;
        }
        if (endereco.cep || endereco.postalcode) {
            campos.postalcode = String(
                endereco.cep || endereco.postalcode
            ).replace(/\D/g, "");
        }
        if (!street && !campos.postalcode) {
            throw new Error("Informe o endereço ou CEP para localizar o ponto.");
        }

        const respostaMapa = await fetch(
            `https://nominatim.openstreetmap.org/search?${new URLSearchParams(campos)}`
        );
        if (!respostaMapa.ok) {
            throw new Error("Não foi possível localizar o endereço no mapa.");
        }

        const resultados = await respostaMapa.json();
        if (!resultados.length) {
            throw new Error(
                "Endereço não encontrado. Confira o número ou marque o local no mapa."
            );
        }

        return {
            cep: String(endereco.cep || endereco.postalcode || "")
                .replace(/\D/g, ""),
            latitude: Number(resultados[0].lat),
            longitude: Number(resultados[0].lon)
        };
    },

    async buscarPorCep(valor, enderecoDetalhado = {}) {
        const cep = String(valor || "").replace(/\D/g, "");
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

        return this.buscarPorEndereco({
            ...enderecoDetalhado,
            endereco: enderecoDetalhado.endereco
                || enderecoDetalhado.logradouro
                || endereco.logradouro,
            bairro: enderecoDetalhado.bairro || endereco.bairro,
            cidade: enderecoDetalhado.cidade || endereco.localidade,
            estado: enderecoDetalhado.estado || endereco.uf,
            cep
        });
    }
};
