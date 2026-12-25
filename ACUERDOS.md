# Acuerdos de diseño de la urna electrónica

> **Kyber:** la clave AES deja de viajar en claro y desaparece Diffie-Hellman.
> * Cada entidad tiene un par **Kyber (ML-KEM-768)**, **nuevo en cada votación**. **El ADMIN
>   es la Entidad Certificadora:** al empezar la fase 2 vacía `claves_publicas.json` y
>   `datos/claves_kyber/`, genera su propio par (`generar_par_propio`) y crea el de SKGA,
>   RECOGIDA y RECUENTO (`certificar`): publica la pública, entrega el par por un canal seguro
>   fuera de la red (`Entidad.recibir_par`) y lo olvida. A cada votante del censo le emite el
>   suyo al llegar su turno; a quien no está en el censo, ninguno. El ADMIN solo guarda su
>   pareja; cada participante guarda la suya (memoria y `datos/claves_kyber/`). Solo el ADMIN
>   escribe `claves_publicas.json` (`ESCRITORES_CLAVES_PUBLICAS`).
> * **Primo p aleatorio:** el ADMIN genera uno nuevo de `BITS_PRIMO = 127` bits en cada
>   inicialización (`Administrador.generar_primo` → `zp.generar_primo`) y lo publica en
>   `opciones.json` (`"p"`). Las funciones de `zp` y `polinomio` reciben `p` como argumento y
>   las entidades lo leen con `urna.primo_publicado()`.
> * **Kyber solo acuerda la clave AES de cada conversación**, una vez, en `conectar`: el que
>   abre lee la pública del otro, genera `K`, encapsula `(s, kem)` y envía `{kem, K' = AES_s(K)}`;
>   el otro desencapsula con su privada y recupera `K`. **Todos los mensajes** de la conversación
>   van solo con AES y `K`. Al desconectar, los dos olvidan `K`.
> * **Fuera Diffie-Hellman** (`DH_*` de `config.py` y sus funciones de `cripto/claves.py`).
> * `datos/claves_kyber/{publicas,privadas}/<entidad>.txt`: copia legible de cada par **solo
>   para la exposición**. El programa nunca lee de ahí la privada.
> * Nuevos: `cripto/kyber.py`, `almacenamiento/claves_publicas.py`, `tests/test_kyber.py`.
> * Eventos para las interfaces: `DIRECTORIO_VACIADO`, `CLAVE_PUBLICADA` (pública y privada),
>   `DIRECTORIO_CLAVES`, `KYBER_CONSULTA`, `KYBER_CIFRADO` (K en claro, `s`, `kem`, `K'`),
>   `KYBER_DESCIFRADO` (privada, `s`, K recuperada) y `CANAL_ABIERTO` (conversación abierta).
>   K y `s` solo van por el bus de eventos para enseñarlos; nunca viajan ni van al registro.

Contrato técnico entre los miembros del grupo. Si alguien cambia algo de aquí,
lo cambia también en `config.py` en el mismo commit.

> **Cambios de diseño (refactorización):**
> * Desaparecen el **comité electoral** (`comite.py`), el **SKRA** (`skra.py`) y,
>   con ellos, la compartición de Shamir (`comparticion.py`).
> * Kb la genera el SKGA, la custodia la recogida durante la votación y la recibe
>   el recuento al cerrar la urna.
> * Ninguna entidad envía texto en claro: cada una cifra con AES lo que envía.
>   (En la primera versión la clave viajaba en claro; ahora se acuerda con Kyber.)
>   `canal_seguro.py` se sustituye por `entidades/entidad.py` + `cripto/sobres.py`.
> * Las dos interfaces (terminal y ventana) usan la misma lógica: `proceso/votacion.py`.

---

## 0. Convenciones de código

| Tema | Acuerdo |
|---|---|
| Lenguaje | Python 3.10+ con `pycryptodome`, `kyber-py` (y `pygame-ce` solo para la ventana) |
| Estilo | Nombres en español, `snake_case`, un docstring breve por función y método |
| Constantes | Solo en `config.py` (`config.NUM_COLUMNAS`, `config.MSG_VOTO`…) |
| Imports | Absolutos desde `urna-electronica/`: `from cripto import aes`, `import config` |
| Ejecución | Desde `urna-electronica/`: `python main.py` y `python -m pytest` |
| Índices | Columnas 0..9 en código y ficheros; la interfaz las muestra como 1..10 |
| Bytes en mensajes | Claves en hexadecimal; textos cifrados en Base64 (`str`); enteros como `int` de JSON |
| Errores | `ValueError` dato incorrecto o manipulado (incluida la etiqueta GCM) · `PermissionError` sin permiso · `KeyError` DNI fuera del censo · `RuntimeError` estado incorrecto (sin canal, sin Kb, sin columnas) |

---

## 2. Parámetros (`config.py`)

| Constante | Valor | Para qué |
|---|---|---|
| `NUM_VOTANTES` / `NUM_COLUMNAS` | 10 | Personas en el censo y columnas de la urna |
| `BITS_PRIMO` | 127 | Tamaño del primo p **aleatorio** de cada votación (Z_p de alfas, polinomios y votos); se publica en `opciones.json` |
| `GRADO_POLINOMIO` | votantes + 1 = 11 | ≥ 9 para que una fila no delate la columna h |
| `TAM_MIN_CONJUNTO` / `TAM_MAX_CONJUNTO` | 2²⁰ / 2⁴⁰ | Tamaño de C_1 y C_2, que el ADMIN sortea en cada votación (posición al azar en Z_p) |
| `AES_TAM_CLAVE` / `NONCE` / `TAG` | 32 / 12 / 16 bytes | AES-256-GCM |
| `KYBER_TAM_PUBLICA` / `PRIVADA` / `CIFRADO` | 1184 / 2400 / 1088 bytes | ML-KEM-768 |
| `RUTA_CLAVES_PUBLICAS` | `datos/claves_publicas.json` | Directorio de claves públicas Kyber |
| `DIR_CLAVES_KYBER` | `datos/claves_kyber/` | Copia de los pares (también privadas) para la exposición |

---

## 3. AES (`cripto/aes.py`)

* AES-256-GCM, nonce aleatorio de 12 bytes nuevo en cada cifrado.
* Salida: `Base64(nonce + texto_cifrado + etiqueta)` como `str`.
* `cifrar_entero(n)` cifra `str(n)` en UTF-8.

| Qué se cifra | Clave | AAD |
|---|---|---|
| Datos de un mensaje | Clave AES de la conversación `K` | JSON `{"emisor","receptor","seq"}` |
| `K` en el acuerdo Kyber | Secreto `s` encapsulado con la pública del otro | JSON `{"emisor","receptor","kyber"}` |
| Celda `m` de la fila 2 | Kb | `"fila2:{m}"` |
| Marca del censo | Kb | `"marca:{dni}"` |

```text
aes.cifrar(datos, clave, aad=b"") -> str
aes.descifrar(cifrado, clave, aad=b"") -> bytes        # ValueError si falla
aes.cifrar_entero(n, clave, aad=b"") -> str
aes.descifrar_entero(cifrado, clave, aad=b"") -> int
```

---

## 4. Claves (`cripto/claves.py`)

```text
Kb        = 32 bytes aleatorios (los genera el SKGA)
K         = 32 bytes aleatorios por conversación (los genera el que la abre)
huella(k) = 8 primeros hex de SHA-256(k)               # solo para mostrar, nunca la clave
```

### Kyber (`cripto/kyber.py`, `almacenamiento/claves_publicas.py`)

```text
publica, privada = kyber.generar_par()                 # ML-KEM-768
secreto, kem     = kyber.encapsular(publica_receptor)  # secreto de 32 bytes
secreto          = kyber.desencapsular(privada, kem)   # solo el dueño de la privada
claves_publicas.publicar(entidad, publica, quien)      # PermissionError si quien != entidad
claves_publicas.clave_publica(entidad) -> bytes        # KeyError si no está
claves_publicas.vaciar(quien)                          # solo ADMIN, al empezar cada votación
claves_publicas.exportar_par(entidad, pub, priv, quien) # copia para la exposición
claves_publicas.cargar_exposicion() -> {entidad: {"publica", "privada"}}
```

---

## 5. Mensajes entre entidades

### Acuerdo Kyber y sobres (`cripto/sobres.py`)

Una vez por conversación (`sobres.acordar_clave` / `sobres.recuperar_clave`):

```json
{"emisor": "21234567R", "receptor": "RECOGIDA",
 "kem": "<cifrado Kyber de s, Base64>", "clave": "<AES_s(K), Base64>"}
```

Cada mensaje (`sobres.cerrar` / `sobres.abrir`):

```json
{"emisor": "21234567R", "receptor": "RECOGIDA", "seq": 1, "cifrado": "<AES_K({tipo, datos})>"}
```

### Responsabilidades de cada entidad (`entidades/entidad.py`)

```text
Entidad(nombre)                    # sin claves hasta que la Entidad Certificadora le dé su par
admin.certificar(e)                # ADMIN crea el par de e, publica la pública, se lo entrega y lo olvida
e.recibir_par(pub, priv, "ADMIN")  # e custodia su par (memoria + datos/claves_kyber/)
a.conectar(b)                      # Kyber: a lee la pública de b, acuerdan K (b.aceptar_conexion)
sobre = a.cifrar_mensaje(b.entidad, tipo, datos)            # AES con K
tipo, datos = b.descifrar_mensaje(sobre, *tipos_esperados)  # AES con K
a.desconectar(b)                   # ambos olvidan K
```

`descifrar_mensaje` rechaza: sobres para otro receptor, `seq` repetido o menor
(reenvío), cabecera o datos manipulados (GCM) y tipos inesperados. Sin conversación
abierta con el emisor lanza `RuntimeError`. `aceptar_conexion` rechaza acuerdos dirigidos a
otro o manipulados (`kem` o `K'`).

Patrón de conversación: **el que inicia abre el canal, cifra y llama al método del
otro pasándole el sobre; el otro devuelve un sobre de respuesta (o nada).**

### Tabla de mensajes

| Nº | Emisor → Receptor | `tipo` | `datos` | Lo recibe |
|---|---|---|---|---|
| 1 | ADMIN → SKGA | `INICIAR` | `{"motivo"}` | `skga.recibir_orden(sobre, recogida)` |
| 2 | SKGA → RECOGIDA | `CLAVE_KB` | `{"kb": hex}` | `recogida.recibir_kb(sobre)` |
| 3 | Votante → RECOGIDA | `PETICION_PAPELETA` | `{"dni"}` | `recogida.atender_peticion(sobre)` |
| 4 | RECOGIDA → Votante | `PAPELETA` | `{"coeficientes", "alfas", "h"}` | respuesta de 3 |
| 4' | RECOGIDA → Votante | `RECHAZO` | `{"motivo"}` | respuesta de 3 o 5 |
| 5 | Votante → RECOGIDA | `VOTO` | `{"dni", "valor"}` con `valor = p(α_h) + c mod P` | `recogida.atender_voto(sobre)` |
| 6 | RECOGIDA → Votante | `CONFIRMACION` | `{"dni", "fila"}` | respuesta de 5 |
| 7 | ADMIN → RECOGIDA | `REINICIAR` | `{"motivo"}` | `recogida.recibir_orden(sobre)` |
| 8 | ADMIN → RECOGIDA | `CERRAR` | `{"motivo"}` | `recogida.recibir_orden(sobre, recuento)` |
| 9 | RECOGIDA → RECUENTO | `CLAVE_KB` | `{"kb": hex}` | `recuento.recibir_kb(sobre)` |

Solo el ADMIN da órdenes, solo el SKGA entrega Kb a la recogida y solo la recogida
al recuento (si no, `PermissionError`).

**Motivos de rechazo** (`config.MOTIVO_*`): `"DNI no está en el censo"`,
`"Ya ha votado"`, `"Papeleta pendiente"`, `"Sin papeleta"`, `"Urna cerrada"`,
`"Error al registrar el voto"`. Una papeleta pendiente caduca al cerrarse el canal.

### Ciclo de vida de Kb

```
SKGA (genera) ──2──▶ RECOGIDA (votación) ──9──▶ RECUENTO (escrutinio)
   olvida               olvida al cerrar            olvida al terminar
```

---

## 6. Codificación de votos (`matematicas/codificacion.py`)

| Opción | Código | Error c | Resultado |
|---|---|---|---|
| Sí | 1 | al azar en C_1 (sorteado en esta votación) | `SI` |
| No | 2 | al azar en C_2 (sorteado en esta votación) | `NO` |
| Abstención | 0 | 0 | `ABSTENCION` |
| Nulo | 9 | valor de Z_p fuera de C_1, C_2 y 0 | `NULO` |

C_1 y C_2 **no son fijos**: `codificacion.sortear_conjuntos()` elige en cada votación su
tamaño (entre `TAM_MIN_CONJUNTO` y `TAM_MAX_CONJUNTO`) y su posición en [1, p−1], disjuntos
y sin el 0, y el orden entre ellos también es aleatorio. El ADMIN los publica en
`opciones.json`; el votante (`elegir_valor`) y el recuento (`decodificar`) los leen de ahí.

```text
fila_v[m] = p_v(α_m)              si m ≠ h
fila_v[h] = p_v(α_h) + c_v
fila 2    : control[m] = E_Kb( D_Kb(control[m]) + p_v(α_m) )   con nonce nuevo
recuento  : c de la columna m = Σ_v fila_v[m] − D_Kb(control[m])   (mod P)
```

Una columna sin votante da 0 → `ABSTENCION`.

---

## 7. Ficheros

| Fichero | Formato | Escriben |
|---|---|---|
| `recursos/lista_votantes.txt` | `dni;nombre` por línea (entrada, solo lectura) | — |
| `datos/opciones.json` | JSON | ADMIN |
| `datos/censo.txt` | `dni;nombre;marca` (`-` = no ha votado) | ADMIN, RECOGIDA |
| `datos/urna.txt` | Líneas `ALFAS`, `CONTROL`, `VOTO`…, `RESULTADO`, `TOTALES` | SKGA, RECOGIDA, RECUENTO |
| `datos/comprobantes/<dni>.json` | `{"dni","coeficientes","alfas","h","valor","fila"}` | solo ese DNI |
| `datos/registro_canal.log` | Lo que viaja por la red | `interfaz/registro.py` |
| `datos/claves_publicas.json` | `{"<entidad>": "<pública Kyber hex>"}` | cada entidad solo la suya |
| `datos/claves_kyber/{publicas,privadas}/<entidad>.txt` | hex en líneas de 64 (solo exposición) | cada entidad solo el suyo |

Las líneas que empiezan por `#` y las vacías se ignoran. Toda escritura es atómica
(temporal + renombrado) y recibe `quien`; sin permiso lanza `PermissionError`.
El ADMIN limpia `datos/` al empezar una votación nueva.

**Operación atómica de la recogida:** calcula en memoria la urna nueva (fila de voto
+ fila 2 recifrada) y el censo nuevo (marca `E_Kb(h)`), los guarda y, si algo falla,
restaura ambos y responde `RECHAZO` con `"Error al registrar el voto"`.

**Reinicio:** tras `REINICIAR`, la recogida descarta las papeletas pendientes y
recupera las columnas ocupadas descifrando con Kb las marcas del censo.

### `registro_canal.log`

```text
2026-10-28T22:36:51 | ADMIN -> SKGA | KYBER | kem=SToZ…HI4= | clave=Ti0K…1Frj
2026-10-28T22:36:51 | EVENTO | Conversación ADMIN-SKGA abierta (clave AES acordada con Kyber)
2026-10-28T22:36:51 | ADMIN -> SKGA | seq=1 | KVuc…DckDs=
```

Ni los datos, ni el tipo del mensaje, ni la clave AES aparecen en claro.

---

## 8. Interfaces y eventos

* `proceso/votacion.py` (`Votacion`): `preparar()`, `votar(dni, eleccion)`,
  `votar_todos(eleccion)`, `intentos_de_fraude()`, `cerrar_y_recontar()`, `ejecutar()`.
* `eleccion` es una opción fija o una función `(votante, papeleta) -> opción`, a la
  que se llama **después** de recibir y resolver la papeleta. La terminal lee del
  teclado; la ventana abre la papeleta y espera al clic.
* `proceso/eventos.py`: la lógica emite eventos (`FASE`, `KB_GENERADA`,
  `MENSAJE_ENVIADO`, `VOTO_REGISTRADO`, `RESULTADO`…) con copias de los datos. La
  terminal los narra (`consola.Narrador`) y la ventana los anima
  (`interfaz/grafica/director.py`). Sin suscriptores no hacen nada.

---

## 9. Pruebas

| Comando | Qué lanza |
|---|---|
| `python -m pytest` | Todo |
| `python -m pytest tests/test_aes.py` | Un fichero |
| `python -m pytest -k rechaza` | Por palabra en el nombre |
| `python -m unittest discover tests` | Sin pytest |

`tests/apoyo.py` redirige todas las rutas de `config` a una carpeta temporal, por
eso `almacenamiento/` y `registro.py` leen `config.RUTA_*` en cada llamada.
