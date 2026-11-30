# -*- coding: utf-8 -*-
"""Validación matemática oficial de documentos fiscales, NUSS e IBAN en España."""
import re

LETRAS_DNI = "TRWAGMYFPDXBNJZSQVHLCKE"
LETRAS_CONTROL_CIF = "JABCDEFGHI"

TIPOS_SOCIEDAD_CIF = {
    "A": "Sociedad Anónima (S.A.)",
    "B": "Sociedad de Responsabilidad Limitada (S.L.)",
    "C": "Sociedad Colectiva",
    "D": "Sociedad Comanditaria",
    "E": "Comunidad de Bienes / Herencia Yacente",
    "F": "Sociedad Cooperativa",
    "G": "Asociación",
    "H": "Comunidad de Propietarios",
    "J": "Sociedad Civil",
    "N": "Entidad Extranjera",
    "P": "Corporación Local",
    "Q": "Organismo Público",
    "R": "Congregación o Institución Religiosa",
    "S": "Órgano de la Administración del Estado o CC.AA.",
    "U": "Unión Temporal de Empresas (UTE)",
    "V": "Otros tipos no definidos",
    "W": "Establecimiento permanente de entidad no residente",
}

PROVINCIAS_FISCALES = {
    "01": "Álava", "02": "Albacete", "03": "Alicante", "04": "Almería", "05": "Ávila",
    "06": "Badajoz", "07": "Islas Baleares", "08": "Barcelona", "09": "Burgos", "10": "Cáceres",
    "11": "Cádiz", "12": "Castellón", "13": "Ciudad Real", "14": "Córdoba", "15": "A Coruña",
    "16": "Cuenca", "17": "Girona", "18": "Granada", "19": "Guadalajara", "20": "Guipúzcoa",
    "21": "Huelva", "22": "Huesca", "23": "Jaén", "24": "León", "25": "Lleida",
    "26": "La Rioja", "27": "Lugo", "28": "Madrid", "29": "Málaga", "30": "Murcia",
    "31": "Navarra", "32": "Ourense", "33": "Asturias", "34": "Palencia", "35": "Las Palmas",
    "36": "Pontevedra", "37": "Salamanca", "38": "Santa Cruz de Tenerife", "39": "Cantabria", "40": "Segovia",
    "41": "Sevilla", "42": "Soria", "43": "Tarragona", "44": "Teruel", "45": "Toledo",
    "46": "Valencia", "47": "Valladolid", "48": "Vizcaya", "49": "Zamora", "50": "Zaragoza",
    "51": "Ceuta", "52": "Melilla",
    # Códigos adicionales oficiales de Hacienda para CIF (Madrid, Barcelona, Valencia, etc.)
    **{str(k): "Barcelona" for k in range(58, 69)},
    **{str(k): "Madrid" for k in range(78, 89)},
    "91": "Sevilla", "92": "Málaga", "93": "Málaga", "96": "Valencia", "97": "Valencia", "98": "Valencia",
}

BANCOS_ESPANA = {
    "0049": "Banco Santander",
    "0030": "Banco Santander (ex Banesto)",
    "0075": "Banco Santander (ex Banco Popular)",
    "0182": "BBVA (Banco Bilbao Vizcaya Argentaria)",
    "2100": "CaixaBank",
    "2038": "CaixaBank (ex Bankia)",
    "0081": "Banco Sabadell",
    "0128": "Bankinter",
    "1465": "ING Bank España",
    "0073": "Openbank",
    "2085": "Ibercaja Banco",
    "2103": "Unicaja Banco",
    "2095": "Kutxabank",
    "2080": "ABANCA",
    "3058": "Cajamar Caja Rural",
    "0239": "EVO Banco",
    "1544": "MyInvestor / Andbank España",
    "1583": "Revolut Bank (sucursal España)",
    "0061": "Banca March",
    "0186": "Banco Mediolanum",
    "3035": "Laboral Kutxa",
    "0216": "Targobank",
}


def limpiar_codigo(valor: str) -> str:
    return re.sub(r"[\s\-\.]", "", (valor or "").upper())


def validar_documento_es(documento: str) -> dict:
    doc = limpiar_codigo(documento)
    if not doc:
        return {"valido": False, "tipo": None, "normalizado": "", "detalles": {}, "error": "Documento vacío."}

    # 1. DNI / NIF (8 dígitos + letra)
    if re.fullmatch(r"\d{8}[A-Z]", doc):
        num = int(doc[:8])
        letra_esperada = LETRAS_DNI[num % 23]
        ok = doc[8] == letra_esperada
        return {
            "valido": ok,
            "tipo": "DNI/NIF",
            "normalizado": doc,
            "detalles": {"numero": doc[:8], "letra_control": doc[8], "letra_esperada": letra_esperada},
            "error": None if ok else f"Letra de control incorrecta (esperada: {letra_esperada}).",
        }

    # 2. NIE (X/Y/Z + 7 dígitos + letra)
    if re.fullmatch(r"[XYZ]\d{7}[A-Z]", doc):
        mapa = {"X": "0", "Y": "1", "Z": "2"}
        num = int(mapa[doc[0]] + doc[1:8])
        letra_esperada = LETRAS_DNI[num % 23]
        ok = doc[8] == letra_esperada
        return {
            "valido": ok,
            "tipo": "NIE",
            "normalizado": doc,
            "detalles": {"prefijo": doc[0], "letra_control": doc[8], "letra_esperada": letra_esperada},
            "error": None if ok else f"Letra de control NIE incorrecta (esperada: {letra_esperada}).",
        }

    # 3. CIF (Letra + 7 dígitos + Dígito/Letra)
    if re.fullmatch(r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]", doc):
        tipo_letra = doc[0]
        digitos = doc[1:8]
        control = doc[8]
        suma_pares = sum(int(digitos[i]) for i in (1, 3, 5))
        suma_impares = 0
        for i in (0, 2, 4, 6):
            doble = int(digitos[i]) * 2
            suma_impares += (doble // 10) + (doble % 10)
        unidad = (suma_pares + suma_impares) % 10
        dig_ctrl = (10 - unidad) % 10
        let_ctrl = LETRAS_CONTROL_CIF[dig_ctrl]

        if tipo_letra in "KPQSNRW":
            ok = control == let_ctrl
            esperado = let_ctrl
        elif tipo_letra in "ABEH":
            ok = control == str(dig_ctrl)
            esperado = str(dig_ctrl)
        else:
            ok = control in (str(dig_ctrl), let_ctrl)
            esperado = f"{dig_ctrl} o {let_ctrl}"

        prov_cod = digitos[:2]
        return {
            "valido": ok,
            "tipo": "CIF",
            "normalizado": doc,
            "detalles": {
                "tipo_sociedad": TIPOS_SOCIEDAD_CIF.get(tipo_letra, "Entidad jurídica"),
                "codigo_provincia": prov_cod,
                "provincia_fiscal": PROVINCIAS_FISCALES.get(prov_cod, "No asignada / Especial"),
                "control_esperado": esperado,
            },
            "error": None if ok else f"Dígito/letra de control CIF incorrecto (esperado: {esperado}).",
        }

    # 4. NUSS / NAF (Número Seguridad Social de 12 dígitos)
    if re.fullmatch(r"\d{12}", doc):
        prov = int(doc[:2])
        numero = int(doc[2:10])
        ctrl = int(doc[10:12])
        if numero < 10_000_000:
            base = prov * 10_000_000 + numero
        else:
            base = int(doc[:10])
        ctrl_esperado = base % 97
        ok = (1 <= prov <= 53 or prov == 66) and (ctrl == ctrl_esperado)
        return {
            "valido": ok,
            "tipo": "NUSS/NAF",
            "normalizado": doc,
            "detalles": {
                "provincia_ss": PROVINCIAS_FISCALES.get(doc[:2], "Especial"),
                "control_recibido": f"{ctrl:02d}",
                "control_esperado": f"{ctrl_esperado:02d}",
            },
            "error": None if ok else f"Dígitos de control NUSS incorrectos (esperado: {ctrl_esperado:02d}).",
        }

    return {
        "valido": False,
        "tipo": "DESCONOCIDO",
        "normalizado": doc,
        "detalles": {},
        "error": "Formato no reconocido como DNI, NIE, CIF o NUSS español.",
    }


def validar_iban_es(iban: str) -> dict:
    cod = limpiar_codigo(iban)
    if not cod:
        return {"valido": False, "normalizado": "", "detalles": {}, "error": "IBAN vacío."}
    if not re.fullmatch(r"ES\d{22}", cod):
        return {
            "valido": False,
            "normalizado": cod,
            "detalles": {},
            "error": "Un IBAN español debe comenzar por ES seguido de 22 dígitos.",
        }

    reordenado = cod[4:] + "1428" + cod[2:4]
    ok = int(reordenado) % 97 == 1
    entidad = cod[4:8]
    oficina = cod[8:12]
    dc = cod[12:14]
    cuenta = cod[14:24]
    formateado = " ".join(cod[i:i + 4] for i in range(0, 24, 4))

    return {
        "valido": ok,
        "normalizado": cod,
        "formateado": formateado,
        "detalles": {
            "pais": "ES",
            "codigo_entidad": entidad,
            "entidad_bancaria": BANCOS_ESPANA.get(entidad, "Entidad bancaria española registrada"),
            "oficina": oficina,
            "digitos_control": dc,
            "cuenta": cuenta,
        },
        "error": None if ok else "El dígito de control IBAN (módulo 97) no es válido.",
    }
