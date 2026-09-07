
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime

from app.extt import db
from app.modelo.animal_perdido import AnimalPerdido
from app.modelo.pet import Pet


animais_perdidos_bp = Blueprint(
    "animais_perdidos",
    __name__,
    url_prefix="/api/animais-perdidos"
)




def transformar_animal(animal):
    return {
        "id": animal.id,
        "pet_id": animal.pet_id,
        "usuario_id": animal.usuario_id,
        "data_desaparecimento": str(
            animal.data_desaparecimento
        ),
        "local_desaparecimento": animal.local_desaparecimento,
        "cidade": animal.cidade,
        "estado": animal.estado,
        "latitude": float(animal.latitude)
        if animal.latitude is not None else None,
        "longitude": float(animal.longitude)
        if animal.longitude is not None else None,
        "descricao": animal.descricao,
        "foto": animal.foto,
        "contato": animal.contato,
        "status": animal.status,
        "criado_em": str(animal.criado_em),
        "atualizado_em": str(animal.atualizado_em)
    }





@animais_perdidos_bp.route("", methods=["POST"])
@jwt_required()
def cadastrar_animal_perdido():

    usuario_id = get_jwt_identity()

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    pet_id = dados.get("pet_id")
    data_desaparecimento = dados.get(
        "data_desaparecimento"
    )
    local_desaparecimento = dados.get(
        "local_desaparecimento"
    )
    cidade = dados.get("cidade")
    estado = dados.get("estado")

    
    

    if not pet_id:
        return jsonify({
            "erro": "pet_id é obrigatório"
        }), 400

    if not data_desaparecimento:
        return jsonify({
            "erro": "Data do desaparecimento é obrigatória"
        }), 400

    if not local_desaparecimento:
        return jsonify({
            "erro": "Local do desaparecimento é obrigatório"
        }), 400

    if not cidade:
        return jsonify({
            "erro": "Cidade é obrigatória"
        }), 400

    if not estado:
        return jsonify({
            "erro": "Estado é obrigatório"
        }), 400

    
    

    pet = Pet.query.filter_by(
        id=pet_id,
        usuario_id=usuario_id
    ).first()

    if not pet:
        return jsonify({
            "erro": "Pet não encontrado ou não pertence ao usuário"
        }), 404

    
    

    anuncio_existente = AnimalPerdido.query.filter(
        AnimalPerdido.pet_id == pet_id,
        AnimalPerdido.status == "perdido"
    ).first()

    if anuncio_existente:
        return jsonify({
            "erro": "Este pet já possui um anúncio de desaparecimento ativo"
        }), 409

        

    try:

        data_formatada = datetime.strptime(
            data_desaparecimento,
            "%Y-%m-%d %H:%M:%S"
        )

    except ValueError:

        return jsonify({
            "erro": "Data inválida. Use o formato YYYY-MM-DD HH:MM:SS"
        }), 400

    
    

    latitude = dados.get("latitude")
    longitude = dados.get("longitude")

    if latitude is not None:

        try:
            latitude = float(latitude)
        except (TypeError, ValueError):
            return jsonify({
                "erro": "Latitude inválida"
            }), 400

        if latitude < -90 or latitude > 90:
            return jsonify({
                "erro": "Latitude deve estar entre -90 e 90"
            }), 400

    if longitude is not None:

        try:
            longitude = float(longitude)
        except (TypeError, ValueError):
            return jsonify({
                "erro": "Longitude inválida"
            }), 400

        if longitude < -180 or longitude > 180:
            return jsonify({
                "erro": "Longitude deve estar entre -180 e 180"
            }), 400

    
    

    animal = AnimalPerdido(
        pet_id=pet_id,
        usuario_id=usuario_id,
        data_desaparecimento=data_formatada,
        local_desaparecimento=local_desaparecimento,
        cidade=cidade,
        estado=estado,
        latitude=latitude,
        longitude=longitude,
        descricao=dados.get("descricao"),
        foto=dados.get("foto"),
        contato=dados.get("contato"),
        status="perdido"
    )

    db.session.add(animal)
    db.session.commit()

    return jsonify({
        "mensagem": "Animal perdido cadastrado com sucesso",
        "animal_perdido": transformar_animal(animal)
    }), 201




@animais_perdidos_bp.route("", methods=["GET"])
@jwt_required()
def listar_animais_perdidos():

    animais = AnimalPerdido.query.filter_by(
        status="perdido"
    ).order_by(
        AnimalPerdido.criado_em.desc()
    ).all()

    return jsonify([
        transformar_animal(animal)
        for animal in animais
    ]), 200





@animais_perdidos_bp.route(
    "/<int:animal_id>",
    methods=["GET"]
)
@jwt_required()
def buscar_animal_perdido(animal_id):

    animal = AnimalPerdido.query.get(animal_id)

    if not animal:
        return jsonify({
            "erro": "Animal perdido não encontrado"
        }), 404

    return jsonify(
        transformar_animal(animal)
    ), 200




@animais_perdidos_bp.route(
    "/<int:animal_id>",
    methods=["PUT"]
)
@jwt_required()
def editar_animal_perdido(animal_id):

    usuario_id = get_jwt_identity()

    animal = AnimalPerdido.query.get(animal_id)

    if not animal:
        return jsonify({
            "erro": "Animal perdido não encontrado"
        }), 404
    
    

    if str(animal.usuario_id) != str(usuario_id):

        return jsonify({
            "erro": "Você não tem permissão para editar este anúncio"
        }), 403

    dados = request.get_json()

    if not dados:

        return jsonify({
            "erro": "Dados não enviados"
        }), 400



    if "pet_id" in dados:

        pet = Pet.query.filter_by(
            id=dados["pet_id"],
            usuario_id=usuario_id
        ).first()

        if not pet:

            return jsonify({
                "erro": "Pet não encontrado ou não pertence ao usuário"
            }), 404

        outro_anuncio = AnimalPerdido.query.filter(
            AnimalPerdido.pet_id == dados["pet_id"],
            AnimalPerdido.status == "perdido",
            AnimalPerdido.id != animal_id
        ).first()

        if outro_anuncio:

            return jsonify({
                "erro": "Este pet já possui outro anúncio de desaparecimento ativo"
            }), 409

        animal.pet_id = dados["pet_id"]


    if "data_desaparecimento" in dados:

        try:

            animal.data_desaparecimento = datetime.strptime(
                dados["data_desaparecimento"],
                "%Y-%m-%d %H:%M:%S"
            )

        except ValueError:

            return jsonify({
                "erro": "Data inválida. Use o formato YYYY-MM-DD HH:MM:SS"
            }), 400


    if "local_desaparecimento" in dados:

        animal.local_desaparecimento = dados[
            "local_desaparecimento"
        ]

    
    

    if "cidade" in dados:

        animal.cidade = dados["cidade"]

    
    

    if "estado" in dados:

        animal.estado = dados["estado"]

    
    

    if "latitude" in dados:

        if dados["latitude"] is None:

            animal.latitude = None

        else:

            try:
                latitude = float(dados["latitude"])
            except (TypeError, ValueError):
                return jsonify({
                    "erro": "Latitude inválida"
                }), 400

            if latitude < -90 or latitude > 90:

                return jsonify({
                    "erro": "Latitude deve estar entre -90 e 90"
                }), 400

            animal.latitude = latitude


    

    if "longitude" in dados:

        if dados["longitude"] is None:

            animal.longitude = None

        else:

            try:
                longitude = float(dados["longitude"])
            except (TypeError, ValueError):
                return jsonify({
                    "erro": "Longitude inválida"
                }), 400

            if longitude < -180 or longitude > 180:

                return jsonify({
                    "erro": "Longitude deve estar entre -180 e 180"
                }), 400

            animal.longitude = longitude

    
    

    if "descricao" in dados:

        animal.descricao = dados["descricao"]

    

    if "foto" in dados:

        animal.foto = dados["foto"]

   

    if "contato" in dados:

        animal.contato = dados["contato"]

    

    if "status" in dados:

        status_permitidos = [
            "perdido",
            "encontrado",
            "cancelado"
        ]

        if dados["status"] not in status_permitidos:

            return jsonify({
                "erro": "Status inválido. Use perdido, encontrado ou cancelado"
            }), 400

        animal.status = dados["status"]


    

    animal.atualizado_em = datetime.utcnow()

    db.session.commit()

    return jsonify({
        "mensagem": "Animal perdido atualizado com sucesso",
        "animal_perdido": transformar_animal(animal)
    }), 200




@animais_perdidos_bp.route(
    "/<int:animal_id>",
    methods=["DELETE"]
)
@jwt_required()
def excluir_animal_perdido(animal_id):

    usuario_id = get_jwt_identity()

    animal = AnimalPerdido.query.get(animal_id)

    if not animal:

        return jsonify({
            "erro": "Animal perdido não encontrado"
        }), 404
    

    if str(animal.usuario_id) != str(usuario_id):

        return jsonify({
            "erro": "Você não tem permissão para excluir este anúncio"
        }), 403

    db.session.delete(animal)
    db.session.commit()

    return jsonify({
        "mensagem": "Animal perdido excluído com sucesso"
    }), 200

