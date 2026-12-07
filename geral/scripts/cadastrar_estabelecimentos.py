"""Cadastra pet shops e veterinários de Ponta Grossa/PR (idempotente por CNPJ).

Uso (na pasta geral/, com DATABASE_URL apontando para o banco):
    python scripts/cadastrar_estabelecimentos.py            # sem coordenadas
    python scripts/cadastrar_estabelecimentos.py --geocode  # busca lat/long (Nominatim)

Sem latitude/longitude o estabelecimento não aparece no mapa.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app  # noqa: E402
from app.extt import db  # noqa: E402
from app.modelo.petshop import PetShop  # noqa: E402

P, V = "petshop", "veterinario"
# tipo, fantasia, razão, cnpj, tel, email, rua, nº, bairro, cep, descrição
DADOS = [
 (P, "Reino das Patas", "Reino das Patas Comércio de Produtos Pet Ltda", "14.725.836/0001-21", "(42) 99721-3421", "contato@reinodaspatas.com.br", "Rua Barão do Cerro Azul", "490", "Centro", "84010-210", "Loja completa com banho, tosa higiênica, rações super premium e brinquedos educativos."),
 (P, "Vila dos Bichos Pet Store", "Vila dos Bichos Estética e Comércio Pet Ltda", "25.836.914/0001-32", "(42) 99732-4522", "atendimento@viladosbichos.com.br", "Rua Ermelino de Leão", "815", "Olarias", "84035-000", "Banho terapêutico, tosa na tesoura, acessórios personalizados e entrega em domicílio."),
 (P, "Estação Pet & Jardim", "Estação Pet Agropecuária e Jardinagem Ltda", "36.914.725/0001-43", "(42) 99743-5623", "vendas@estacaopetpg.com.br", "Avenida Visconde de Mauá", "1680", "Oficinas", "84040-290", "Rações em pacotes fechados e a granel, antipulgas, comedouros e itens para aves e roedores."),
 (P, "Pelos & Plumas", "Pelos & Plumas Artigos Animais ME", "47.159.263/0001-54", "(42) 99754-6724", "contato@peloseplumas.com.br", "Rua Teixeira Mendes", "530", "Uvaranas", "84031-000", "Espaço acolhedor com estética animal sem estresse, hidratação de pelagem e petiscos naturais."),
 (P, "Clubinho do Pet", "Clubinho do Pet Serviços e Acessórios Ltda", "58.263.741/0001-65", "(42) 99765-7825", "oi@clubinhodopet.com.br", "Rua Siqueira Campos", "940", "Uvaranas", "84031-030", "Creche diária para cães de pequeno porte, banho e tosa e boutique com coleiras e guias."),
 (P, "Império Canino & Felino", "Império Canino Distribuidora Pet Ltda", "69.374.852/0001-76", "(42) 99776-8926", "suporte@imperiocanino.com.br", "Rua Anita Garibaldi", "370", "Órfãs", "84015-050", "Grande variedade de rações medicamentosas, areias higiênicas e caixas de transporte."),
 (P, "Laço de Fita Pet Boutique", "Laço de Fita Estética Animal ME", "71.485.963/0001-87", "(42) 99787-9027", "lacodefitapet@email.com.br", "Rua Julia Wanderley", "610", "Centro", "84010-170", "Especializada em penteados, tosa bebê, perfumaria hipoalergênica e roupinhas sazonais."),
 (P, "Ponto do Focinho", "Ponto do Focinho Comércio de Rações Ltda", "82.596.147/0001-98", "(42) 99798-0128", "contato@pontodofocinho.com.br", "Avenida General Carlos Cavalcanti", "2450", "Uvaranas", "84030-000", "Atendimento rápido no balcão e delivery, linha completa de higiene dental e vermífugos."),
 (P, "Casa do Mascote", "Casa do Mascote Produtos Veterinários e Pet Ltda", "93.617.258/0001-09", "(42) 99809-1229", "atendimento@casadomascotepg.com.br", "Rua Benjamim Constant", "455", "Centro", "84010-380", "Pet shop tradicional com banho, tosa, caminhas ortopédicas e acessórios para passeio."),
 (P, "Ninho & Patinha", "Ninho & Patinha Artigos para Animais Ltda", "15.926.374/0001-10", "(42) 99810-2330", "ninhoepatinha@email.com.br", "Rua Maria Rita Perpétuo da Cruz", "320", "Neves", "84020-340", "Loja de bairro com foco em gatos e cães pequenos, fontes bebedouro e arranhadores."),
 (V, "Clínica Veterinária Santa Clara", "Santa Clara Medicina Veterinária Ltda", "16.273.849/0001-21", "(42) 99821-3431", "contato@vetsantaclara.com.br", "Rua Prefeito Brasílio Ribas", "480", "São José", "84015-530", "Consultas clínicas, vacinação anual, microchipagem e emissão de atestados de viagem."),
 (V, "VetSul Clínica & Cirurgia", "VetSul Serviços Médicos Veterinários Ltda", "27.384.951/0001-32", "(42) 99832-4532", "recepcao@vetsulpg.com.br", "Rua Engenheiro Schamber", "390", "Centro", "84010-340", "Clínica veterinária com centro cirúrgico equipado, anestesia inalatória e internação dia."),
 (V, "Consultório Veterinário Gato & Cão", "Gato & Cão Atendimento Veterinário ME", "38.495.162/0001-43", "(42) 99843-5633", "contato@gatoecaovet.com.br", "Rua Bonifácio Vilela", "640", "Centro", "84010-330", "Consultório com sala de espera separada para felinos, consultas preventivas e exames de sangue."),
 (V, "Instituto Veterinário Araucária", "Instituto Veterinário Araucária S/S Ltda", "49.516.273/0001-54", "(42) 99854-6734", "agendamentos@vetaraucaria.com.br", "Avenida München", "710", "Centro", "84010-420", "Especialidades veterinárias em ortopedia, fisioterapia animal, acupuntura e reabilitação."),
 (V, "Clínica Vet Nova Rússia", "Clínica Veterinária Nova Rússia Ltda", "51.627.384/0001-65", "(42) 99865-7835", "vetnovarussia@email.com.br", "Rua Bento Ribeiro", "520", "Nova Rússia", "84070-060", "Atendimento clínico geral, controle de endoparasitas, curativos e acompanhamento geriátrico."),
 (V, "VetNorte Saúde Animal", "VetNorte Clínica e Laboratório Veterinário Ltda", "62.738.495/0001-76", "(42) 99876-8936", "contato@vetnortepg.com.br", "Rua Almirante Barroso", "830", "Jardim Carvalho", "84015-430", "Laboratório próprio de análises clínicas veterinárias, hemograma rápido e consultas de rotina."),
 (V, "Clínica Veterinária Integrar", "Integrar Medicina Veterinária Preventiva Ltda", "73.849.516/0001-87", "(42) 99887-9037", "atendimento@integrarvet.com.br", "Rua Santos Dumont", "415", "Centro", "84010-360", "Nutrição clínica veterinária, endocrinologia, protocolos de vacinação e orientação comportamental."),
 (V, "ProntoVet Atendimento Animal", "ProntoVet Urgências Veterinárias Ltda", "84.951.627/0001-98", "(42) 99898-0138", "plantao@prontovetpg.com.br", "Avenida Bispo Dom Geraldo Pellanda", "1090", "Uvaranas", "84032-000", "Plantão clínico e cirúrgico, fluidoterapia, oxigenoterapia e exames de raio-X digital."),
 (V, "Clínica Vet Pata Amiga", "Pata Amiga Serviços Veterinários ME", "95.162.738/0001-09", "(42) 99909-1239", "pataamigavet@email.com.br", "Rua Rio Grande do Sul", "275", "Órfãs", "84015-020", "Consultas acessíveis, castração agendada, vacinas polivalentes e acompanhamento pós-cirúrgico."),
 (V, "VetEssence Clínica & Oftalmologia", "VetEssence Especialidades Veterinárias Ltda", "17.283.945/0001-10", "(42) 99910-2340", "contato@vetessence.com.br", "Rua Tiradentes", "760", "Centro", "84010-190", "Clínica geral com atendimento especializado em oftalmologia veterinária e dermatologia."),
]


def geocodar(rua, numero, bairro):
    import requests
    r = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"street": f"{numero} {rua}", "city": "Ponta Grossa",
                "state": "Paraná", "country": "Brazil", "format": "json", "limit": 1},
        headers={"User-Agent": "petisko-seed"}, timeout=15,
    )
    time.sleep(1.1)
    res = r.json() if r.ok else []
    return (float(res[0]["lat"]), float(res[0]["lon"])) if res else (None, None)


def main():
    geo = "--geocode" in sys.argv
    app = create_app()
    with app.app_context():
        novos = 0
        for (tipo, nome, razao, cnpj, tel, email, rua, num, bairro, cep, desc) in DADOS:
            if PetShop.query.filter_by(cnpj=cnpj).first():
                print("já existe:", nome)
                continue
            lat, lng = geocodar(rua, num, bairro) if geo else (None, None)
            db.session.add(PetShop(
                tipo_estabelecimento=tipo, nome_fantasia=nome, razao_social=razao,
                cnpj=cnpj, telefone=tel, email=email, endereco=rua, numero=num,
                bairro=bairro, cidade="Ponta Grossa", estado="PR", cep=cep,
                latitude=lat, longitude=lng, descricao=desc, ativo=True,
            ))
            novos += 1
            print("cadastrado:", nome, "(sem coordenadas)" if lat is None else "")
        db.session.commit()
        print(f"{novos} novos registros.")


if __name__ == "__main__":
    main()
