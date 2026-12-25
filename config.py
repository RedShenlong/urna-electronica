"""Parámetros comunes de la urna electrónica. No depende de ningún otro módulo."""

from pathlib import Path


# Votación
NUM_VOTANTES = 10
NUM_COLUMNAS = NUM_VOTANTES
NUM_OPCIONES = 2

# Aritmética de los votos: el primo p NO es fijo. El administrador genera uno al
# azar de BITS_PRIMO bits al inicializar cada votación y lo publica en opciones.json.
BITS_PRIMO = 127
# Grado = votantes + 1 (11 con 10); >= NUM_COLUMNAS - 1 para que una fila no delate la columna h
GRADO_POLINOMIO = NUM_VOTANTES + 1

# Conjuntos C_i: se sortean en cada votación (tamaño y posición al azar en Z_p)
TAM_MIN_CONJUNTO = 2**20
TAM_MAX_CONJUNTO = 2**40
VALOR_ABSTENCION = 0

OPCION_SI = 1
OPCION_NO = 2
OPCION_ABSTENCION = 0
OPCION_NULO = 9
OPCIONES_VALIDAS = (OPCION_SI, OPCION_NO, OPCION_ABSTENCION, OPCION_NULO)
NOMBRE_OPCION = {
    OPCION_SI: "Sí",
    OPCION_NO: "No",
    OPCION_ABSTENCION: "Abstención",
    OPCION_NULO: "Nulo",
}

RESULTADO_SI = "SI"
RESULTADO_NO = "NO"
RESULTADO_ABSTENCION = "ABSTENCION"
RESULTADO_NULO = "NULO"
RESULTADOS = (RESULTADO_SI, RESULTADO_NO, RESULTADO_ABSTENCION, RESULTADO_NULO)

# AES-256-GCM
AES_TAM_CLAVE = 32
AES_TAM_NONCE = 12
AES_TAM_TAG = 16

# AAD de lo que se cifra con Kb: impide mover celdas o marcas de sitio
AAD_FILA_CONTROL = "fila2:{columna}"
AAD_MARCA_CENSO = "marca:{dni}"

# Kyber (ML-KEM-768, FIPS 203): al abrir cada conversación acuerda la clave AES de la sesión
KYBER_NOMBRE = "ML-KEM-768"
KYBER_TAM_PUBLICA = 1184
KYBER_TAM_PRIVADA = 2400
KYBER_TAM_CIFRADO = 1088

# Entidades
ENTIDAD_ADMIN = "ADMIN"
ENTIDAD_SKGA = "SKGA"
ENTIDAD_RECOGIDA = "RECOGIDA"
ENTIDAD_RECUENTO = "RECUENTO"

# Tipos de mensaje (viajan siempre dentro del cifrado)
MSG_CLAVE_KB = "CLAVE_KB"
MSG_PETICION_PAPELETA = "PETICION_PAPELETA"
MSG_PAPELETA = "PAPELETA"
MSG_RECHAZO = "RECHAZO"
MSG_VOTO = "VOTO"
MSG_CONFIRMACION = "CONFIRMACION"
MSG_REINICIAR = "REINICIAR"
MSG_INICIAR = "INICIAR"
MSG_CERRAR = "CERRAR"

# Motivos de rechazo de la recogida
MOTIVO_FUERA_CENSO = "DNI no está en el censo"
MOTIVO_YA_VOTO = "Ya ha votado"
MOTIVO_PENDIENTE = "Papeleta pendiente"
MOTIVO_SIN_PAPELETA = "Sin papeleta"
MOTIVO_URNA_CERRADA = "Urna cerrada"
MOTIVO_ERROR_REGISTRO = "Error al registrar el voto"
MOTIVO_VOTACION_TERMINADA = "Votación terminada antes de votar"

# Permisos de escritura
ESCRITORES_OPCIONES = {ENTIDAD_ADMIN}
ESCRITORES_CENSO = {ENTIDAD_ADMIN, ENTIDAD_RECOGIDA}
ESCRITORES_URNA = {ENTIDAD_SKGA, ENTIDAD_RECOGIDA, ENTIDAD_RECUENTO}
ESCRITORES_DATOS = {ENTIDAD_ADMIN}
# El administrador es la Entidad Certificadora: solo él escribe el directorio de claves públicas
ESCRITORES_CLAVES_PUBLICAS = {ENTIDAD_ADMIN}

# Rutas
DIR_BASE = Path(__file__).resolve().parent
RUTA_LISTA_VOTANTES = DIR_BASE / "recursos" / "lista_votantes.txt"
DIR_DATOS = DIR_BASE / "datos"
RUTA_OPCIONES = DIR_DATOS / "opciones.json"
RUTA_CENSO = DIR_DATOS / "censo.txt"
RUTA_URNA = DIR_DATOS / "urna.txt"
DIR_COMPROBANTES = DIR_DATOS / "comprobantes"
RUTA_REGISTRO = DIR_DATOS / "registro_canal.log"
RUTA_CLAVES_PUBLICAS = DIR_DATOS / "claves_publicas.json"
# Copia legible de los pares Kyber (públicas y privadas) SOLO para la exposición
DIR_CLAVES_KYBER = DIR_DATOS / "claves_kyber"

CODIFICACION = "utf-8"

# Formato de censo.txt y urna.txt
TXT_SEPARADOR = ";"
TXT_COMENTARIO = "#"
TXT_SIN_MARCA = "-"
URNA_ALFAS = "ALFAS"
URNA_CONTROL = "CONTROL"
URNA_VOTO = "VOTO"
URNA_RESULTADO = "RESULTADO"
URNA_TOTALES = "TOTALES"

# JSON legible en disco y compacto/ordenado cuando se cifra
JSON_INDENT = 2
JSON_SEPARADORES = (",", ":")
JSON_ORDENAR_CLAVES = True

# DNI español: 8 cifras y letra de control
LETRAS_DNI = "TRWAGMYFPDXBNJZSQVHLCKE"
