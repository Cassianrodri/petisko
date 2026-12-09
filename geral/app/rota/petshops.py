
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

from flask import Blueprint, request, jsonify
from flask import current_app, send_from_directory, url_for
from sqlalchemy.exc import SQLAlchemyError

from app.seguranca.permissoes import exigir_tipo
from app.extt import db
from app.catalogo_estabelecimentos import CATALOGO_ESTABELECIMENTOS
from app.modelo.catalogo_estabelecimento_override import (
    CatalogoEstabelecimentoOverride,
)
from app.modelo.petshop import PetShop
from app.modelo.usuario import Usuario
from app.uti.validators import validar_telefone


petshops_bp = Blueprint(
    "petshops",
    __name__,
    url_prefix="/api/petshops"
)

FORMATOS_FOTO = {
    ".jpg": ("jpeg", lambda conteudo: conteudo.startswith(b"\xff\xd8\xff")),
    ".jpeg": ("jpeg", lambda conteudo: conteudo.startswith(b"\xff\xd8\xff")),
    ".png": ("png", lambda conteudo: conteudo.startswith(b"\x89PNG\r\n\x1a\n")),
    ".webp": (
        "webp",
        lambda conteudo: conteudo.startswith(b"RIFF") and conteudo[8:12] == b"WEBP",
    ),
}
TIPOS_ESTABELECIMENTO = ("petshop", "veterinario")
CHAVE_CATALOGO_EXCLUIDO = "_excluido"
CAMPOS_CATALOGO_EDITAVEIS = {
    "nome_fantasia",
    "tipo_estabelecimento",
    "razao_social",
    "cnpj",
    "telefone",
    "email",
    "endereco",
    "numero",
    "bairro",
    "cidade",
    "estado",
    "cep",
    "latitude",
    "longitude",
    "descricao",
    "horario_funcionamento",
    "foto",
    "ativo",
}


def _catalogo_por_id(catalogo_id):
    return next(
        (
            estabelecimento
            for estabelecimento in CATALOGO_ESTABELECIMENTOS
            if estabelecimento["id"] == catalogo_id
        ),
        None,
    )


def _sobrescritas_catalogo():
    return {
        sobrescrita.catalogo_id: sobrescrita.dados
        for sobrescrita in CatalogoEstabelecimentoOverride.query.all()
    }


def _catalogo_esta_excluido(dados):
    return (
        isinstance(dados, dict)
        and dados.get(CHAVE_CATALOGO_EXCLUIDO) is True
    )


def _catalogo_efetivo():
    sobrescritas = _sobrescritas_catalogo()
    return [
        {
            **estabelecimento,
            **sobrescritas.get(estabelecimento["id"], {}),
            "id": estabelecimento["id"],
        }
        for estabelecimento in CATALOGO_ESTABELECIMENTOS
        if not _catalogo_esta_excluido(
            sobrescritas.get(estabelecimento["id"])
        )
    ]


def _serializar_catalogo_admin(estabelecimento, tem_sobrescrita):
    return {
        **estabelecimento,
        "origem": "codigo",
        "tem_sobrescrita": tem_sobrescrita,
    }


def _validar_sobrescrita_catalogo(estabelecimento, atual, dados):
    if not isinstance(dados, dict) or not dados:
        return None, "Dados não enviados"

    campos_desconhecidos = set(dados) - CAMPOS_CATALOGO_EDITAVEIS
    if campos_desconhecidos:
        return None, "A solicitação contém campos não editáveis"

    efetivo = {**estabelecimento, **(atual.dados if atual else {})}
    alteracoes = {}
    limites = {
        "nome_fantasia": 150,
        "razao_social": 200,
        "cnpj": 18,
        "telefone": 20,
        "email": 120,
        "endereco": 255,
        "numero": 20,
        "bairro": 100,
        "cidade": 100,
        "estado": 2,
        "cep": 10,
        "descricao": 5000,
        "horario_funcionamento": 2000,
        "foto": 255,
    }
    obrigatorios = {"nome_fantasia", "endereco", "cidade", "estado"}

    for campo, valor in dados.items():
        if campo == "tipo_estabelecimento":
            if valor not in TIPOS_ESTABELECIMENTO:
                return None, "O tipo deve ser petshop ou veterinario"
            alteracoes[campo] = valor
            continue

        if campo == "ativo":
            if not isinstance(valor, bool):
                return None, "O campo ativo deve ser verdadeiro ou falso"
            alteracoes[campo] = valor
            continue

        if campo in ("latitude", "longitude"):
            continue

        if campo not in limites:
            return None, f"Campo inválido: {campo}"
        if valor is not None and not isinstance(valor, str):
            return None, f"Campo inválido: {campo}"

        valor = valor.strip() if valor else None
        if campo in obrigatorios and not valor:
            return None, f"O campo {campo} é obrigatório"
        if valor and len(valor) > limites[campo]:
            return None, f"O campo {campo} excede o limite permitido"
        if campo == "telefone" and valor and not validar_telefone(valor):
            return None, "Informe um telefone brasileiro válido com DDD"
        if campo == "estado" and valor and len(valor) != 2:
            return None, "O estado deve conter 2 letras"
        if campo == "foto" and valor:
            foto_url = urlparse(valor)
            if foto_url.scheme not in ("http", "https") or not foto_url.netloc:
                return None, "A foto deve usar uma URL pública HTTP ou HTTPS"
        alteracoes[campo] = valor

    if "latitude" in dados or "longitude" in dados:
        localizacao = {
            "latitude": dados.get("latitude", efetivo["latitude"]),
            "longitude": dados.get("longitude", efetivo["longitude"]),
        }
        latitude, longitude, erro = validar_localizacao(localizacao)
        if erro:
            return None, erro
        alteracoes["latitude"] = latitude
        alteracoes["longitude"] = longitude

    novo_efetivo = {**efetivo, **alteracoes}
    diferencas = {
        campo: novo_efetivo[campo]
        for campo in CAMPOS_CATALOGO_EDITAVEIS
        if novo_efetivo[campo] != estabelecimento[campo]
    }
    return diferencas, None


def foto_petshop_url(petshop):
    if not petshop.foto:
        return None

    caminho = Path(petshop.foto)
    if caminho.name == petshop.foto and caminho.suffix.lower() in FORMATOS_FOTO:
        return url_for("petshops.obter_foto_petshop", petshop_id=petshop.id)

    return petshop.foto


def transformar_petshop(petshop):
    return {
        "id": petshop.id,
        "usuario_id": petshop.usuario_id,
        "nome_fantasia": petshop.nome_fantasia,
        "tipo_estabelecimento": petshop.tipo_estabelecimento,
        "razao_social": petshop.razao_social,
        "cnpj": petshop.cnpj,
        "telefone": petshop.telefone,
        "email": petshop.email,
        "endereco": petshop.endereco,
        "numero": petshop.numero,
        "bairro": petshop.bairro,
        "cidade": petshop.cidade,
        "estado": petshop.estado,
        "cep": petshop.cep,
        "latitude": float(petshop.latitude)
        if petshop.latitude is not None else None,
        "longitude": float(petshop.longitude)
        if petshop.longitude is not None else None,
        "descricao": petshop.descricao,
        "horario_funcionamento": petshop.horario_funcionamento,
        "foto": foto_petshop_url(petshop),
        "ativo": petshop.ativo,
        "criado_em": str(petshop.criado_em)
    }



def validar_localizacao(dados):

    latitude = dados.get("latitude")
    longitude = dados.get("longitude")

    
    if latitude is not None:

        try:
            latitude = float(latitude)
        except (TypeError, ValueError):
            return None, None, "Latitude inválida"

        if latitude < -90 or latitude > 90:
            return None, None, "Latitude deve estar entre -90 e 90"

    
    if longitude is not None:

        try:
            longitude = float(longitude)
        except (TypeError, ValueError):
            return None, None, "Longitude inválida"

        if longitude < -180 or longitude > 180:
            return None, None, "Longitude deve estar entre -180 e 180"

    if (latitude is None) != (longitude is None):
        return None, None, "Latitude e longitude devem ser informadas juntas"

    return latitude, longitude, None



@petshops_bp.route("", methods=["POST"])
@exigir_tipo("admin")
def cadastrar_petshop():

    dados = request.get_json(silent=True) or request.form

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    tipo_estabelecimento = dados.get("tipo_estabelecimento", "petshop")
    if tipo_estabelecimento not in TIPOS_ESTABELECIMENTO:
        return jsonify({
            "erro": "O tipo deve ser petshop ou veterinario"
        }), 400

    telefone = dados.get("telefone")
    if telefone is not None and not isinstance(telefone, str):
        return jsonify({"erro": "Telefone inválido"}), 400
    telefone = telefone.strip() if telefone else None
    if telefone and not validar_telefone(telefone):
        return jsonify({
            "erro": "Informe um telefone brasileiro válido com DDD"
        }), 400

    
    nome_fantasia = dados.get("nome_fantasia")
    endereco = dados.get("endereco")
    cidade = dados.get("cidade")
    estado = dados.get("estado")

    if not nome_fantasia:
        return jsonify({
            "erro": "Nome fantasia é obrigatório"
        }), 400

    if not endereco:
        return jsonify({
            "erro": "Endereço é obrigatório"
        }), 400

    if not cidade:
        return jsonify({
            "erro": "Cidade é obrigatória"
        }), 400

    if not estado:
        return jsonify({
            "erro": "Estado é obrigatório"
        }), 400

    
    cnpj = dados.get("cnpj")

    if cnpj:

        cnpj_existente = PetShop.query.filter_by(
            cnpj=cnpj
        ).first()

        if cnpj_existente:
            return jsonify({
                "erro": "Este CNPJ já está cadastrado"
            }), 409

    
    latitude, longitude, erro_localizacao = validar_localizacao(
        dados
    )

    if erro_localizacao:

        return jsonify({
            "erro": erro_localizacao
        }), 400

    if latitude is None:
        return jsonify({
            "erro": "Informe a localização do pet shop para que ele apareça no mapa"
        }), 400

    arquivo = request.files.get("foto")
    foto = dados.get("foto")
    if arquivo and arquivo.filename:
        extensao = Path(arquivo.filename).suffix.lower()
        formato = FORMATOS_FOTO.get(extensao)
        if not formato:
            return jsonify({
                "erro": "Formato inválido. Envie uma imagem JPG, PNG ou WEBP."
            }), 400

        assinatura = arquivo.read(12)
        arquivo.seek(0)
        if not formato[1](assinatura):
            return jsonify({
                "erro": "O arquivo enviado não corresponde a uma imagem válida."
            }), 400

        foto = f"{uuid4().hex}{extensao}"
    else:
        arquivo = None

    petshop = PetShop(
        usuario_id=None,
        nome_fantasia=nome_fantasia,
        tipo_estabelecimento=tipo_estabelecimento,
        razao_social=dados.get("razao_social"),
        cnpj=cnpj,
        telefone=telefone,
        email=dados.get("email"),
        endereco=endereco,
        numero=dados.get("numero"),
        bairro=dados.get("bairro"),
        cidade=cidade,
        estado=estado,
        cep=dados.get("cep"),
        latitude=latitude,
        longitude=longitude,
        descricao=dados.get("descricao"),
        horario_funcionamento=dados.get(
            "horario_funcionamento"
        ),
        foto=foto,
        ativo=True
    )

    caminho_arquivo = None
    if arquivo:
        diretorio = Path(current_app.config["PETSHOP_UPLOAD_FOLDER"])
        diretorio.mkdir(parents=True, exist_ok=True)
        caminho_arquivo = diretorio / foto
        arquivo.save(caminho_arquivo)

    db.session.add(petshop)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        if caminho_arquivo:
            caminho_arquivo.unlink(missing_ok=True)
        raise

    return jsonify({
        "mensagem": "PetShop cadastrado com sucesso",
        "petshop": transformar_petshop(petshop)
    }), 201


@petshops_bp.route("/<int:petshop_id>/foto", methods=["GET"])
def obter_foto_petshop(petshop_id):
    petshop = db.session.get(PetShop, petshop_id)
    if not petshop or not petshop.foto:
        return jsonify({"erro": "Foto do pet shop não encontrada"}), 404

    caminho = Path(petshop.foto)
    formato = FORMATOS_FOTO.get(caminho.suffix.lower())
    if caminho.name != petshop.foto or not formato:
        return jsonify({"erro": "Foto do pet shop não encontrada"}), 404

    return send_from_directory(
        current_app.config["PETSHOP_UPLOAD_FOLDER"],
        caminho.name,
        mimetype=f"image/{formato[0]}",
    )


@petshops_bp.route("", methods=["GET"])
@exigir_tipo("admin")
def listar_petshops():

    petshops = PetShop.query.order_by(
        PetShop.nome_fantasia.asc()
    ).all()

    return jsonify([
        transformar_petshop(petshop)
        for petshop in petshops
    ]), 200


@petshops_bp.route("/mapa", methods=["GET"])
def listar_petshops_para_mapa():
    petshops_banco = PetShop.query.filter_by(
        ativo=True
    ).order_by(
        PetShop.nome_fantasia.asc()
    ).all()

    petshops_catalogo = [
        {
            "id": petshop["id"],
            "nome_fantasia": petshop["nome_fantasia"],
            "tipo_estabelecimento": petshop["tipo_estabelecimento"],
            "telefone": petshop["telefone"],
            "endereco": petshop["endereco"],
            "numero": petshop["numero"],
            "bairro": petshop["bairro"],
            "cidade": petshop["cidade"],
            "estado": petshop["estado"],
            "cep": petshop["cep"],
            "foto": petshop["foto"],
            "latitude": petshop["latitude"],
            "longitude": petshop["longitude"],
            "descricao": petshop["descricao"],
            "horario_funcionamento": petshop["horario_funcionamento"],
            "ativo": petshop["ativo"],
        }
        for petshop in _catalogo_efetivo()
        if petshop["ativo"]
    ]
    petshops_persistidos = [
        {
            "id": petshop.id,
            "nome_fantasia": petshop.nome_fantasia,
            "tipo_estabelecimento": petshop.tipo_estabelecimento,
            "telefone": petshop.telefone,
            "endereco": petshop.endereco,
            "numero": petshop.numero,
            "bairro": petshop.bairro,
            "cidade": petshop.cidade,
            "estado": petshop.estado,
            "cep": petshop.cep,
            "foto": foto_petshop_url(petshop),
            "latitude": float(petshop.latitude)
            if petshop.latitude is not None else None,
            "longitude": float(petshop.longitude)
            if petshop.longitude is not None else None,
            "descricao": petshop.descricao,
            "horario_funcionamento": petshop.horario_funcionamento,
            "ativo": True,
        }
        for petshop in petshops_banco
    ]

    petshops = petshops_catalogo + petshops_persistidos
    petshops.sort(key=lambda petshop: petshop["nome_fantasia"].casefold())
    return jsonify(petshops), 200


@petshops_bp.route("/meus", methods=["GET"])
@exigir_tipo("admin")
def buscar_meus_petshops():
    petshops = PetShop.query.order_by(
        PetShop.id.asc()
    ).all()
    return jsonify([
        transformar_petshop(petshop)
        for petshop in petshops
    ]), 200


@petshops_bp.route("/catalogo", methods=["GET"])
@exigir_tipo("admin")
def listar_catalogo_para_administracao():
    sobrescritas = _sobrescritas_catalogo()
    return jsonify([
        _serializar_catalogo_admin(
            {
                **estabelecimento,
                **sobrescritas.get(estabelecimento["id"], {}),
                "id": estabelecimento["id"],
            },
            estabelecimento["id"] in sobrescritas,
        )
        for estabelecimento in CATALOGO_ESTABELECIMENTOS
        if not _catalogo_esta_excluido(
            sobrescritas.get(estabelecimento["id"])
        )
    ]), 200


@petshops_bp.route("/catalogo/<string:catalogo_id>", methods=["GET"])
@exigir_tipo("admin")
def buscar_estabelecimento_catalogo(catalogo_id):
    estabelecimento = _catalogo_por_id(catalogo_id)
    if not estabelecimento:
        return jsonify({"erro": "Estabelecimento do catálogo não encontrado"}), 404

    sobrescrita = db.session.get(
        CatalogoEstabelecimentoOverride,
        catalogo_id,
    )
    if sobrescrita and _catalogo_esta_excluido(sobrescrita.dados):
        return jsonify({"erro": "Estabelecimento do catálogo não encontrado"}), 404

    efetivo = {
        **estabelecimento,
        **(sobrescrita.dados if sobrescrita else {}),
        "id": estabelecimento["id"],
    }
    return jsonify(_serializar_catalogo_admin(
        efetivo,
        sobrescrita is not None,
    )), 200


@petshops_bp.route(
    "/catalogo/<string:catalogo_id>",
    methods=["PUT"],
)
@exigir_tipo("admin")
def editar_estabelecimento_catalogo(catalogo_id):
    estabelecimento = _catalogo_por_id(catalogo_id)
    if not estabelecimento:
        return jsonify({"erro": "Estabelecimento do catálogo não encontrado"}), 404

    sobrescrita = db.session.get(
        CatalogoEstabelecimentoOverride,
        catalogo_id,
    )
    if sobrescrita and _catalogo_esta_excluido(sobrescrita.dados):
        return jsonify({"erro": "Estabelecimento do catálogo não encontrado"}), 404

    dados = request.get_json(silent=True)
    diferencas, erro = _validar_sobrescrita_catalogo(
        estabelecimento,
        sobrescrita,
        dados,
    )
    if erro:
        return jsonify({"erro": erro}), 400

    if diferencas:
        if sobrescrita is None:
            sobrescrita = CatalogoEstabelecimentoOverride(
                catalogo_id=catalogo_id,
                dados=diferencas,
            )
            db.session.add(sobrescrita)
        else:
            sobrescrita.dados = diferencas
    elif sobrescrita is not None:
        db.session.delete(sobrescrita)

    db.session.commit()
    efetivo = {
        **estabelecimento,
        **diferencas,
        "id": estabelecimento["id"],
    }
    return jsonify({
        "mensagem": "Estabelecimento atualizado com sucesso",
        "estabelecimento": _serializar_catalogo_admin(
            efetivo,
            bool(diferencas),
        ),
    }), 200


@petshops_bp.route(
    "/catalogo/<string:catalogo_id>",
    methods=["DELETE"],
)
@exigir_tipo("admin")
def excluir_estabelecimento_catalogo(catalogo_id):
    estabelecimento = _catalogo_por_id(catalogo_id)
    if not estabelecimento:
        return jsonify({"erro": "Estabelecimento do catálogo não encontrado"}), 404

    sobrescrita = db.session.get(
        CatalogoEstabelecimentoOverride,
        catalogo_id,
    )
    if sobrescrita and _catalogo_esta_excluido(sobrescrita.dados):
        return jsonify({"erro": "Estabelecimento do catálogo não encontrado"}), 404

    if sobrescrita is None:
        sobrescrita = CatalogoEstabelecimentoOverride(
            catalogo_id=catalogo_id,
            dados={CHAVE_CATALOGO_EXCLUIDO: True},
        )
        db.session.add(sobrescrita)
    else:
        sobrescrita.dados = {CHAVE_CATALOGO_EXCLUIDO: True}

    db.session.commit()
    return jsonify({
        "mensagem": "Estabelecimento removido permanentemente do catálogo"
    }), 200


@petshops_bp.route("/me", methods=["GET"])
@exigir_tipo("admin")
def buscar_meu_petshop():
    return jsonify({
        "erro": "O administrador não possui um pet shop próprio. Consulte /meus."
    }), 404



@petshops_bp.route(
    "/<int:petshop_id>",
    methods=["GET"]
)
@exigir_tipo("admin")
def buscar_petshop(petshop_id):

    petshop = PetShop.query.get(petshop_id)

    if not petshop:
        return jsonify({
            "erro": "PetShop não encontrado"
        }), 404

    return jsonify(
        transformar_petshop(petshop)
    ), 200



@petshops_bp.route(
    "/<int:petshop_id>",
    methods=["PUT"]
)
@exigir_tipo("admin")
def editar_petshop(petshop_id):

    petshop = PetShop.query.get(petshop_id)

    if not petshop:
        return jsonify({
            "erro": "PetShop não encontrado"
        }), 404

    dados = request.get_json()

    if not dados:

        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    if "tipo_estabelecimento" in dados:
        if dados["tipo_estabelecimento"] not in TIPOS_ESTABELECIMENTO:
            return jsonify({
                "erro": "O tipo deve ser petshop ou veterinario"
            }), 400
        petshop.tipo_estabelecimento = dados["tipo_estabelecimento"]

    if "telefone" in dados:
        telefone = dados["telefone"]
        if telefone is not None and not isinstance(telefone, str):
            return jsonify({"erro": "Telefone inválido"}), 400
        telefone = telefone.strip() if telefone else None
        if telefone and not validar_telefone(telefone):
            return jsonify({
                "erro": "Informe um telefone brasileiro válido com DDD"
            }), 400

    
    if "nome_fantasia" in dados:

        if not dados["nome_fantasia"]:

            return jsonify({
                "erro": "Nome fantasia não pode ficar vazio"
            }), 400

        petshop.nome_fantasia = dados["nome_fantasia"]

    
    if "razao_social" in dados:
        petshop.razao_social = dados["razao_social"]

    
    if "cnpj" in dados:

        novo_cnpj = dados["cnpj"]

        if novo_cnpj != petshop.cnpj:

            if novo_cnpj:

                cnpj_existente = PetShop.query.filter(
                    PetShop.cnpj == novo_cnpj,
                    PetShop.id != petshop_id
                ).first()

                if cnpj_existente:

                    return jsonify({
                        "erro": "Este CNPJ já está cadastrado"
                    }), 409

            petshop.cnpj = novo_cnpj

    if "telefone" in dados:
        petshop.telefone = telefone

    if "email" in dados:
        petshop.email = dados["email"]

    if "endereco" in dados:
        petshop.endereco = dados["endereco"]

    if "numero" in dados:
        petshop.numero = dados["numero"]

    if "bairro" in dados:
        petshop.bairro = dados["bairro"]

    if "cidade" in dados:
        petshop.cidade = dados["cidade"]

    if "estado" in dados:
        petshop.estado = dados["estado"]

    if "cep" in dados:
        petshop.cep = dados["cep"]

    

    if "latitude" in dados or "longitude" in dados:

        dados_localizacao = {
            "latitude": dados.get(
                "latitude",
                petshop.latitude
            ),
            "longitude": dados.get(
                "longitude",
                petshop.longitude
            )
        }

        latitude, longitude, erro_localizacao = validar_localizacao(
            dados_localizacao
        )

        if erro_localizacao:

            return jsonify({
                "erro": erro_localizacao
            }), 400

        if "latitude" in dados:
            petshop.latitude = latitude

        if "longitude" in dados:
            petshop.longitude = longitude

    
    if "descricao" in dados:
        petshop.descricao = dados["descricao"]

    if "horario_funcionamento" in dados:

        petshop.horario_funcionamento = (
            dados["horario_funcionamento"]
        )

    if "foto" in dados:
        petshop.foto = dados["foto"]

    
    if "ativo" in dados:

        if not isinstance(dados["ativo"], bool):

            return jsonify({
                "erro": "O campo ativo deve ser verdadeiro ou falso"
            }), 400

        petshop.ativo = dados["ativo"]

    db.session.commit()

    return jsonify({
        "mensagem": "PetShop atualizado com sucesso",
        "petshop": transformar_petshop(petshop)
    }), 200


@petshops_bp.route(
    "/<int:petshop_id>",
    methods=["DELETE"]
)
@exigir_tipo("admin")
def excluir_petshop(petshop_id):
    petshop = db.session.get(PetShop, petshop_id)

    if not petshop:

        return jsonify({
            "erro": "PetShop não encontrado"
        }), 404

    db.session.delete(petshop)
    db.session.commit()

    return jsonify({
        "mensagem": "PetShop excluído com sucesso"
    }), 200
