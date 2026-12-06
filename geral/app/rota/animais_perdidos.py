
from pathlib import Path

from flask import (
    Blueprint,
    current_app,
    jsonify,
    request,
    send_from_directory,
    url_for,
)
from flask_jwt_extended import (
    get_jwt_identity,
    verify_jwt_in_request,
)
from datetime import datetime
from sqlalchemy.exc import IntegrityError

from app.extt import db
from app.modelo.animal_perdido import AnimalPerdido
from app.modelo.denuncia_animal_perdido import DenunciaAnimalPerdido
from app.modelo.pet import Pet
from app.modelo.usuario import Usuario
from app.seguranca.permissoes import (
    ADMIN_EMAIL,
    exigir_tipo,
    sessao_administrador,
)
from app.uti.validators import validar_telefone


animais_perdidos_bp = Blueprint(
    "animais_perdidos",
    __name__,
    url_prefix="/api/animais-perdidos"
)
FORMATOS_FOTO_PUBLICA = {".jpg", ".jpeg", ".png", ".webp"}




def transformar_animal(animal, incluir_dados_usuario=True):
    pet = (
        db.session.get(Pet, animal.pet_id)
        if animal.pet_id is not None else None
    )
    usuario = (
        Usuario.query.get(animal.usuario_id)
        if incluir_dados_usuario else None
    )
    resultado = {
        "id": animal.id,
        "pet_id": animal.pet_id,
        "pet_nome": pet.nome if pet else animal.animal_nome,
        "pet_especie": pet.especie if pet else animal.animal_especie,
        "pet_raca": pet.raca if pet else animal.animal_raca,
        "pet_sexo": pet.sexo if pet else animal.animal_sexo,
        "pet_data_nascimento": str(pet.data_nascimento)
        if pet and pet.data_nascimento else None,
        "pet_peso": float(pet.peso)
        if pet and pet.peso is not None else None,
        "pet_cor": pet.cor if pet else animal.animal_cor,
        "data_desaparecimento": str(animal.data_desaparecimento),
        "local_desaparecimento": animal.local_desaparecimento,
        "cidade": animal.cidade,
        "estado": animal.estado,
        "latitude": float(animal.latitude)
        if animal.latitude is not None else None,
        "longitude": float(animal.longitude)
        if animal.longitude is not None else None,
        "descricao": animal.descricao,
        "foto": animal.foto,
        "foto_url": url_for(
            "animais_perdidos.obter_foto_animal_perdido",
            animal_id=animal.id,
        ) if (
            pet
            and pet.foto
            and Path(pet.foto).name == pet.foto
            and pet.foto.startswith(f"{pet.id}_")
            and Path(pet.foto).suffix.lower() in FORMATOS_FOTO_PUBLICA
        ) else None,
        "contato": animal.contato,
        "status": animal.status,
        "resolvido": animal.resolvido,
        "criado_em": str(animal.criado_em),
        "atualizado_em": str(animal.atualizado_em)
    }
    if incluir_dados_usuario:
        resultado["usuario_id"] = animal.usuario_id
        resultado["usuario_nome"] = usuario.nome if usuario else None
    return resultado


@animais_perdidos_bp.route(
    "/<int:animal_id>/foto",
    methods=["GET"]
)
def obter_foto_animal_perdido(animal_id):
    animal = AnimalPerdido.query.filter_by(
        id=animal_id,
        status="perdido",
    ).first()
    if not animal:
        return jsonify({"erro": "Foto do animal não encontrada"}), 404

    pet = Pet.query.get(animal.pet_id)
    if (
        not pet
        or not pet.foto
        or Path(pet.foto).name != pet.foto
        or not pet.foto.startswith(f"{pet.id}_")
        or Path(pet.foto).suffix.lower() not in FORMATOS_FOTO_PUBLICA
    ):
        return jsonify({"erro": "Foto do animal não encontrada"}), 404

    return send_from_directory(
        current_app.config["PET_UPLOAD_FOLDER"],
        pet.foto,
        mimetype=f"image/{Path(pet.foto).suffix.lstrip('.').replace('jpg', 'jpeg')}",
    )



@animais_perdidos_bp.route("", methods=["POST"])
@exigir_tipo("tutor")
def cadastrar_animal_perdido():

    usuario_id = get_jwt_identity()

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    pet_id = dados.get("pet_id")
    dados_pet = dados.get("pet")
    dados_animal = dados.get("animal")
    status = dados.get("status", "perdido")
    data_desaparecimento = dados.get(
        "data_desaparecimento"
    )
    local_desaparecimento = dados.get(
        "local_desaparecimento"
    )
    cidade = dados.get("cidade")
    estado = dados.get("estado")
    contato = dados.get("contato")

    if contato is not None and not isinstance(contato, str):
        return jsonify({"erro": "Telefone para contato inválido"}), 400
    contato = contato.strip() if contato else None
    if contato and not validar_telefone(contato):
        return jsonify({
            "erro": "Informe um telefone brasileiro válido com DDD"
        }), 400

    
    

    if status not in ("perdido", "encontrado"):
        return jsonify({
            "erro": "O tipo do anúncio deve ser perdido ou encontrado"
        }), 400

    if status == "encontrado":
        if pet_id is not None or dados_pet is not None:
            return jsonify({
                "erro": (
                    "Um animal encontrado deve ser informado sem associá-lo "
                    "a um pet cadastrado"
                )
            }), 400
        if not isinstance(dados_animal, dict):
            return jsonify({
                "erro": "Informe os dados do animal encontrado"
            }), 400
        if (
            not isinstance(dados_animal.get("nome"), str)
            or not dados_animal["nome"].strip()
            or not isinstance(dados_animal.get("especie"), str)
            or not dados_animal["especie"].strip()
        ):
            return jsonify({
                "erro": "Nome e espécie do animal encontrado são obrigatórios"
            }), 400
        limites_animal = {
            "nome": 100,
            "especie": 50,
            "raca": 100,
            "sexo": 20,
            "cor": 100,
        }
        for campo, limite in limites_animal.items():
            valor = dados_animal.get(campo)
            if valor is not None and (
                not isinstance(valor, str) or len(valor.strip()) > limite
            ):
                return jsonify({
                    "erro": f"O campo {campo} do animal é inválido"
                }), 400
    else:
        if dados_animal is not None:
            return jsonify({
                "erro": "Use os dados de um pet para publicar um animal perdido"
            }), 400
        if (pet_id is None and dados_pet is None) or (
            pet_id is not None and dados_pet is not None
        ):
            return jsonify({
                "erro": "Informe um pet cadastrado ou os dados de um novo pet"
            }), 400

        if dados_pet is not None and not isinstance(dados_pet, dict):
            return jsonify({
                "erro": "Os dados do novo pet são inválidos"
            }), 400

        if dados_pet is not None and (
            not isinstance(dados_pet.get("nome"), str)
            or not dados_pet["nome"].strip()
            or not isinstance(dados_pet.get("especie"), str)
            or not dados_pet["especie"].strip()
        ):
            return jsonify({
                "erro": "Nome e espécie do novo pet são obrigatórios"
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

    
    

    pet_novo = None
    pet = None
    if status == "perdido":
        if dados_pet is not None:
            usuario = db.session.get(Usuario, usuario_id)
            if not usuario or usuario.tipo != "tutor":
                return jsonify({
                    "erro": "Sua conta não pode cadastrar um novo pet"
                }), 403

            pet_novo = Pet(
                usuario_id=usuario_id,
                nome=dados_pet["nome"].strip(),
                especie=dados_pet["especie"].strip(),
                raca=dados_pet.get("raca") or None,
                sexo=dados_pet.get("sexo") or None,
                cor=dados_pet.get("cor") or None,
            )
            pet = pet_novo
        else:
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
                    "erro": (
                        "Este pet já possui um anúncio de desaparecimento "
                        "ativo"
                    )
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

    
    

    if pet_novo:
        db.session.add(pet_novo)
        db.session.flush()

    animal = AnimalPerdido(
        pet_id=pet.id if pet else None,
        animal_nome=(
            dados_animal["nome"].strip() if dados_animal else None
        ),
        animal_especie=(
            dados_animal["especie"].strip() if dados_animal else None
        ),
        animal_raca=(
            (dados_animal.get("raca") or "").strip() or None
            if dados_animal else None
        ),
        animal_sexo=(
            (dados_animal.get("sexo") or "").strip() or None
            if dados_animal else None
        ),
        animal_cor=(
            (dados_animal.get("cor") or "").strip() or None
            if dados_animal else None
        ),
        usuario_id=usuario_id,
        data_desaparecimento=data_formatada,
        local_desaparecimento=local_desaparecimento,
        cidade=cidade,
        estado=estado,
        latitude=latitude,
        longitude=longitude,
        descricao=dados.get("descricao"),
        foto=dados.get("foto"),
        contato=contato,
        status=status
    )

    db.session.add(animal)
    db.session.commit()

    return jsonify({
        "mensagem": "Animal perdido cadastrado com sucesso",
        "animal_perdido": transformar_animal(animal)
    }), 201




@animais_perdidos_bp.route("", methods=["GET"])
def listar_animais_perdidos():
    verify_jwt_in_request(optional=True)
    identity = get_jwt_identity()
    administrador = bool(identity and sessao_administrador())
    usuario_id = None

    if identity and not administrador:
        try:
            usuario_id = int(identity)
        except (TypeError, ValueError):
            usuario_id = None

        usuario = db.session.get(Usuario, usuario_id) if usuario_id else None
        if (
            not usuario
            or usuario.tipo != "tutor"
            or usuario.email.strip().lower() == ADMIN_EMAIL
        ):
            usuario_id = None

    animais = AnimalPerdido.query.filter(
        AnimalPerdido.status.in_(("perdido", "encontrado"))
    ).order_by(
        AnimalPerdido.criado_em.desc()
    ).all()

    denuncias_usuario = set()
    if usuario_id and not administrador:
        denuncias_usuario = {
            animal_id
            for (animal_id,) in db.session.query(
                DenunciaAnimalPerdido.animal_perdido_id
            ).filter_by(usuario_id=usuario_id).all()
        }

    resultado = []
    for animal in animais:
        dados_animal = transformar_animal(
            animal,
            incluir_dados_usuario=False,
        )
        dados_animal["pode_excluir"] = (
            administrador or animal.usuario_id == usuario_id
        )
        dados_animal["pode_denunciar"] = bool(
            usuario_id
            and not administrador
            and animal.usuario_id != usuario_id
        )
        dados_animal["pode_resolver"] = bool(
            usuario_id
            and not administrador
            and animal.usuario_id == usuario_id
            and not animal.resolvido
        )
        dados_animal["ja_denunciado"] = animal.id in denuncias_usuario
        resultado.append(dados_animal)

    return jsonify(resultado), 200


@animais_perdidos_bp.route(
    "/<int:animal_id>/resolver",
    methods=["POST"],
)
@exigir_tipo("tutor")
def resolver_animal_perdido(animal_id):
    usuario_id = get_jwt_identity()
    animal = AnimalPerdido.query.filter_by(id=animal_id).filter(
        AnimalPerdido.status.in_(("perdido", "encontrado"))
    ).first()
    if not animal:
        return jsonify({"erro": "Anúncio não encontrado"}), 404

    if str(animal.usuario_id) != str(usuario_id):
        return jsonify({
            "erro": "Você não tem permissão para resolver este anúncio"
        }), 403

    if not animal.resolvido:
        animal.resolvido = True
        animal.atualizado_em = datetime.utcnow()
        db.session.commit()

    return jsonify({
        "mensagem": "Anúncio marcado como resolvido",
        "animal_perdido": transformar_animal(animal),
    }), 200


@animais_perdidos_bp.route(
    "/<int:animal_id>/denuncias",
    methods=["POST"],
)
@exigir_tipo("tutor")
def denunciar_animal_perdido(animal_id):
    usuario_id = get_jwt_identity()
    animal = AnimalPerdido.query.filter_by(
        id=animal_id,
    ).filter(
        AnimalPerdido.status.in_(("perdido", "encontrado"))
    ).first()
    if not animal:
        return jsonify({"erro": "Animal perdido não encontrado"}), 404

    if str(animal.usuario_id) == str(usuario_id):
        return jsonify({
            "erro": "Você não pode denunciar seu próprio anúncio"
        }), 403

    dados = request.get_json(silent=True)
    motivo = dados.get("motivo") if isinstance(dados, dict) else None
    if not isinstance(motivo, str) or not motivo.strip():
        return jsonify({"erro": "Informe o motivo da denúncia"}), 400

    motivo = motivo.strip()
    if len(motivo) > 1000:
        return jsonify({
            "erro": "O motivo da denúncia deve ter no máximo 1000 caracteres"
        }), 400

    if DenunciaAnimalPerdido.query.filter_by(
        animal_perdido_id=animal.id,
        usuario_id=usuario_id,
    ).first():
        return jsonify({
            "erro": "Você já denunciou este anúncio"
        }), 409

    denuncia = DenunciaAnimalPerdido(
        animal_perdido_id=animal.id,
        usuario_id=usuario_id,
        motivo=motivo,
    )
    db.session.add(denuncia)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if DenunciaAnimalPerdido.query.filter_by(
            animal_perdido_id=animal.id,
            usuario_id=usuario_id,
        ).first():
            return jsonify({
                "erro": "Você já denunciou este anúncio"
            }), 409
        raise

    return jsonify({"mensagem": "Denúncia enviada com sucesso"}), 201


@animais_perdidos_bp.route("/meus", methods=["GET"])
@exigir_tipo("tutor")
def listar_meus_animais_perdidos():
    usuario_id = get_jwt_identity()
    animais = AnimalPerdido.query.filter_by(
        usuario_id=usuario_id,
    ).filter(
        AnimalPerdido.status.in_(("perdido", "encontrado"))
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
@exigir_tipo("tutor", "admin")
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
@exigir_tipo("tutor")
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

    if "contato" in dados:
        contato = dados["contato"]
        if contato is not None and not isinstance(contato, str):
            return jsonify({"erro": "Telefone para contato inválido"}), 400
        contato = contato.strip() if contato else None
        if contato and not validar_telefone(contato):
            return jsonify({
                "erro": "Informe um telefone brasileiro válido com DDD"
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

        animal.contato = contato

    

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

        if dados["status"] == "perdido" and animal.pet_id is None:
            return jsonify({
                "erro": (
                    "Um anúncio de animal encontrado sem pet cadastrado "
                    "não pode ser alterado para perdido"
                )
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
@exigir_tipo("tutor", "admin")
def excluir_animal_perdido(animal_id):

    usuario_id = get_jwt_identity()

    animal = AnimalPerdido.query.get(animal_id)

    if not animal:

        return jsonify({
            "erro": "Animal perdido não encontrado"
        }), 404
    

    if (
        not sessao_administrador()
        and str(animal.usuario_id) != str(usuario_id)
    ):

        return jsonify({
            "erro": "Você não tem permissão para excluir este anúncio"
        }), 403

    DenunciaAnimalPerdido.query.filter_by(
        animal_perdido_id=animal.id
    ).delete()
    db.session.delete(animal)
    db.session.commit()

    return jsonify({
        "mensagem": "Animal perdido excluído com sucesso"
    }), 200
