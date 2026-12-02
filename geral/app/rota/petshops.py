
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.seguranca.permissoes import exigir_tipo
from app.extt import db
from app.modelo.petshop import PetShop
from app.modelo.usuario import Usuario


petshops_bp = Blueprint(
    "petshops",
    __name__,
    url_prefix="/api/petshops"
)



def transformar_petshop(petshop):
    return {
        "id": petshop.id,
        "usuario_id": petshop.usuario_id,
        "nome_fantasia": petshop.nome_fantasia,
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
        "foto": petshop.foto,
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
@exigir_tipo("tutor", "petshop")
def cadastrar_petshop():

    usuario_id = get_jwt_identity()

    usuario = Usuario.query.get(usuario_id)

    if not usuario:
        return jsonify({
            "erro": "Usuário não encontrado"
        }), 404

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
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

    
    petshop = PetShop(
        usuario_id=usuario_id,
        nome_fantasia=nome_fantasia,
        razao_social=dados.get("razao_social"),
        cnpj=cnpj,
        telefone=dados.get("telefone"),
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
        foto=dados.get("foto"),
        ativo=True
    )

    db.session.add(petshop)
    db.session.commit()

    return jsonify({
        "mensagem": "PetShop cadastrado com sucesso",
        "petshop": transformar_petshop(petshop)
    }), 201



@petshops_bp.route("", methods=["GET"])
@jwt_required()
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
    petshops = PetShop.query.filter_by(
        ativo=True
    ).order_by(
        PetShop.nome_fantasia.asc()
    ).all()

    return jsonify([
        {
            "id": petshop.id,
            "nome_fantasia": petshop.nome_fantasia,
            "telefone": petshop.telefone,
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
            "horario_funcionamento": petshop.horario_funcionamento,
            "ativo": True,
        }
        for petshop in petshops
    ]), 200


@petshops_bp.route("/meus", methods=["GET"])
@exigir_tipo("tutor", "petshop")
def buscar_meus_petshops():
    usuario_id = get_jwt_identity()
    petshops = PetShop.query.filter_by(
        usuario_id=usuario_id
    ).order_by(
        PetShop.id.asc()
    ).all()
    return jsonify([
        transformar_petshop(petshop)
        for petshop in petshops
    ]), 200


@petshops_bp.route("/me", methods=["GET"])
@exigir_tipo("tutor", "petshop")
def buscar_meu_petshop():
    usuario_id = get_jwt_identity()
    petshop = PetShop.query.filter_by(
        usuario_id=usuario_id
    ).order_by(
        PetShop.id.asc()
    ).first()
    if not petshop:
        return jsonify({"erro": "Você ainda não cadastrou um pet shop"}), 404

    return jsonify(transformar_petshop(petshop)), 200



@petshops_bp.route(
    "/<int:petshop_id>",
    methods=["GET"]
)
@jwt_required()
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
@jwt_required()
def editar_petshop(petshop_id):

    usuario_id = get_jwt_identity()

    petshop = PetShop.query.get(petshop_id)

    if not petshop:
        return jsonify({
            "erro": "PetShop não encontrado"
        }), 404

    
    if str(petshop.usuario_id) != str(usuario_id):

        return jsonify({
            "erro": "Você não tem permissão para editar este petshop"
        }), 403

    dados = request.get_json()

    if not dados:

        return jsonify({
            "erro": "Dados não enviados"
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
        petshop.telefone = dados["telefone"]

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
@exigir_tipo("tutor", "petshop")
def excluir_petshop(petshop_id):

    usuario_id = get_jwt_identity()

    petshop = PetShop.query.filter_by(
        id=petshop_id,
        usuario_id=usuario_id,
    ).first()

    if not petshop:

        return jsonify({
            "erro": "PetShop não encontrado"
        }), 404

    db.session.delete(petshop)
    db.session.commit()

    return jsonify({
        "mensagem": "PetShop excluído com sucesso"
    }), 200
