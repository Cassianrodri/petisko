import re


_DDDS_BRASILEIROS = frozenset(
    {
        "11", "12", "13", "14", "15", "16", "17", "18", "19",
        "21", "22", "24", "27", "28",
        "31", "32", "33", "34", "35", "37", "38",
        "41", "42", "43", "44", "45", "46", "47", "48", "49",
        "51", "53", "54", "55",
        "61", "62", "63", "64", "65", "66", "67", "68", "69",
        "71", "73", "74", "75", "77", "79",
        "81", "82", "83", "84", "85", "86", "87", "88", "89",
        "91", "92", "93", "94", "95", "96", "97", "98", "99",
    }
)


def normalizar_cpf(cpf):
    return re.sub(r"[^0-9]", "", cpf)


def formatar_cpf(cpf):
    digitos = normalizar_cpf(cpf)
    return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"


def validar_cpf(cpf):
    if not isinstance(cpf, str) or not re.fullmatch(r"[0-9.\-\s]+", cpf):
        return False

    digitos = normalizar_cpf(cpf)
    if len(digitos) != 11 or len(set(digitos)) == 1:
        return False

    primeiro = sum(
        int(digito) * peso
        for digito, peso in zip(digitos[:9], range(10, 1, -1))
    )
    primeiro_digito = (primeiro * 10) % 11
    if primeiro_digito == 10:
        primeiro_digito = 0

    segundo = sum(
        int(digito) * peso
        for digito, peso in zip(digitos[:10], range(11, 1, -1))
    )
    segundo_digito = (segundo * 10) % 11
    if segundo_digito == 10:
        segundo_digito = 0

    return digitos[-2:] == f"{primeiro_digito}{segundo_digito}"


def validar_telefone(telefone):
    if not isinstance(telefone, str):
        return False

    telefone = telefone.strip()
    if not telefone:
        return True
    if not re.fullmatch(r"\+?[0-9\s().-]+", telefone):
        return False
    if telefone.startswith("+") and not telefone.startswith("+55"):
        return False

    digitos = re.sub(r"[^0-9]", "", telefone)
    if telefone.startswith("+55") and len(digitos) in {12, 13}:
        digitos = digitos[2:]
    elif len(digitos) in {12, 13} and digitos.startswith("55"):
        digitos = digitos[2:]

    if len(digitos) not in {10, 11} or len(set(digitos)) == 1:
        return False
    if digitos[:2] not in _DDDS_BRASILEIROS:
        return False

    numero = digitos[2:]
    if len(numero) == 9:
        return numero[0] == "9" and numero[1] in "6789"
    return numero[0] in "2345"
