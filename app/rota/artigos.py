from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.extt import db
from app.modelo.artigo import Artigo
from app.modelo.usuario import Usuario
from datetime import datetime



def verificar_administrador():

    usuario_id = get_jwt_identity()

    usuario = Usuario.query.get(usuario_id)

    if not usuario:
        return False

    return usuario.tipo == "administrador"

artigos_bp = Blueprint(
    "artigos",
    __name__,
    url_prefix="/api/artigos"
)




@artigos_bp.route("", methods=["POST"])
@jwt_required()
def cadastrar_artigo():

    if not verificar_administrador():
        return jsonify({
            "erro": "Apenas administradores podem cadastrar artigos"
        }), 403

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    titulo = dados.get("titulo")
    conteudo = dados.get("conteudo")

    if not titulo or not conteudo:
        return jsonify({
            "erro": "Título e conteúdo são obrigatórios"
        }), 400

    agora = datetime.utcnow()

    artigo = Artigo(
        titulo=titulo,
        resumo=dados.get("resumo"),
        conteudo=conteudo,
        imagem=dados.get("imagem"),
        autor=dados.get("autor"),
        categoria=dados.get("categoria"),
        publicado=dados.get("publicado", False),
        criado_em=agora,
        atualizado_em=agora
    )

    db.session.add(artigo)
    db.session.commit()

    return jsonify({
        "mensagem": "Artigo cadastrado com sucesso",
        "artigo": {
            "id": artigo.id,
            "titulo": artigo.titulo,
            "resumo": artigo.resumo,
            "conteudo": artigo.conteudo,
            "imagem": artigo.imagem,
            "autor": artigo.autor,
            "categoria": artigo.categoria,
            "publicado": artigo.publicado,
            "criado_em": str(artigo.criado_em),
            "atualizado_em": str(artigo.atualizado_em)
        }
    }), 201



@artigos_bp.route("", methods=["GET"])
@jwt_required()
def listar_artigos():

    artigos = Artigo.query.all()

    resultado = []

    for artigo in artigos:

        resultado.append({
            "id": artigo.id,
            "titulo": artigo.titulo,
            "resumo": artigo.resumo,
            "conteudo": artigo.conteudo,
            "imagem": artigo.imagem,
            "autor": artigo.autor,
            "categoria": artigo.categoria,
            "publicado": artigo.publicado,
            "criado_em": str(artigo.criado_em),
            "atualizado_em": str(artigo.atualizado_em)
        })

    return jsonify(resultado), 200



@artigos_bp.route("/<int:artigo_id>", methods=["GET"])
@jwt_required()
def buscar_artigo(artigo_id):

    artigo = Artigo.query.get(artigo_id)

    if not artigo:
        return jsonify({
            "erro": "Artigo não encontrado"
        }), 404

    return jsonify({
        "id": artigo.id,
        "titulo": artigo.titulo,
        "resumo": artigo.resumo,
        "conteudo": artigo.conteudo,
        "imagem": artigo.imagem,
        "autor": artigo.autor,
        "categoria": artigo.categoria,
        "publicado": artigo.publicado,
        "criado_em": str(artigo.criado_em),
        "atualizado_em": str(artigo.atualizado_em)
    }), 200


@artigos_bp.route("/<int:artigo_id>", methods=["PUT"])
@jwt_required()
def editar_artigo(artigo_id):
    
    if not verificar_administrador():
        return jsonify({
            "erro": "Apenas administradores podem editar artigos"
        }), 403

    artigo = Artigo.query.get(artigo_id)

    if not artigo:
        return jsonify({
            "erro": "Artigo não encontrado"
        }), 404

    dados = request.get_json()

    if not dados:
        return jsonify({
            "erro": "Dados não enviados"
        }), 400

    if "titulo" in dados:
        artigo.titulo = dados["titulo"]

    if "resumo" in dados:
        artigo.resumo = dados["resumo"]

    if "conteudo" in dados:
        artigo.conteudo = dados["conteudo"]

    if "imagem" in dados:
        artigo.imagem = dados["imagem"]

    if "autor" in dados:
        artigo.autor = dados["autor"]

    if "categoria" in dados:
        artigo.categoria = dados["categoria"]

    if "publicado" in dados:
        artigo.publicado = dados["publicado"]

    artigo.atualizado_em = datetime.utcnow()

    db.session.commit()

    return jsonify({
        "mensagem": "Artigo atualizado com sucesso",
        "artigo": {
            "id": artigo.id,
            "titulo": artigo.titulo,
            "resumo": artigo.resumo,
            "conteudo": artigo.conteudo,
            "imagem": artigo.imagem,
            "autor": artigo.autor,
            "categoria": artigo.categoria,
            "publicado": artigo.publicado,
            "criado_em": str(artigo.criado_em),
            "atualizado_em": str(artigo.atualizado_em)
        }
    }), 200



@artigos_bp.route("/<int:artigo_id>", methods=["DELETE"])
@jwt_required()
def excluir_artigo(artigo_id):

    if not verificar_administrador():
        return jsonify({
            "erro": "Apenas administradores podem excluir artigos"
        }), 403

    artigo = Artigo.query.get(artigo_id)

    if not artigo:
        return jsonify({
            "erro": "Artigo não encontrado"
        }), 404

    db.session.delete(artigo)
    db.session.commit()

    return jsonify({
        "mensagem": "Artigo excluído com sucesso"
    }), 200



@artigos_bp.route("/publicados", methods=["GET"])
@jwt_required()
def listar_artigos_publicados():

    artigos = Artigo.query.filter_by(
        publicado=True
    ).all()

    resultado = []

    for artigo in artigos:

        resultado.append({
            "id": artigo.id,
            "titulo": artigo.titulo,
            "resumo": artigo.resumo,
            "conteudo": artigo.conteudo,
            "imagem": artigo.imagem,
            "autor": artigo.autor,
            "categoria": artigo.categoria,
            "publicado": artigo.publicado,
            "criado_em": str(artigo.criado_em),
            "atualizado_em": str(artigo.atualizado_em)
        })

    return jsonify(resultado), 200