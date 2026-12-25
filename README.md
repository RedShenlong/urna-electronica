# Urna electrónica poscuántica

**[▶ Juega en el navegador](https://redshenlong.com/urna)**, sin instalar nada.

![Papeleta de votación](docs/papeleta.png)

Simulación en Python del esquema de voto electrónico de **Borrell y Rifà**. Cada persona vota, la
urna suma y al final se conoce el resultado sin saber quién votó qué.

* Los mensajes van cifrados con **AES-256-GCM**.
* La clave AES de cada conversación se acuerda con **Kyber (ML-KEM-768, FIPS 203)** y nunca viaja en claro.
* Las claves, el primo y los conjuntos de opciones son nuevos en cada votación.
* 182 pruebas automáticas, incluidos sobres manipulados, votos dobles y fallos a mitad de una operación.

Hecha en pareja para Teoría de Códigos y Criptografía (Universidad de Almería). Los votantes son inventados.

![Escrutinio](docs/escrutinio.png)

> Es un proyecto para aprender. No sirve para unas elecciones de verdad: por ejemplo, enseña las
> claves en pantalla a propósito y hay que fiarse de que la recogida guarde el secreto.

Hay dos interfaces sobre **la misma lógica** (`proceso/votacion.py`):

* **Terminal**: menú, votación automática o interactiva y visores de urna, censo y registro.
* **Ventana gráfica** (pygame-ce): animación paso a paso de las cuatro fases, con la
  papeleta que rellena el usuario.

## Instalación

Python 3.10 o superior.

```bash
git clone https://github.com/RedShenlong/urna-electronica.git
cd urna-electronica
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # pycryptodome, kyber-py, pytest, pygame-ce
```

`pygame-ce` solo hace falta para la ventana; la terminal y los tests de la lógica
funcionan sin él.

## Ejecución

Siempre desde `urna-electronica/`:

| Comando | Qué hace |
|---|---|
| `python main.py` | Menú de la terminal |
| `python main.py --auto` | Votación automática del ejemplo (5 Sí, 3 No, 1 nulo, 1 abstención) |
| `python main.py --gui` | Ventana gráfica |
| `python main.py --gui --demo` | Ventana gráfica empezando directamente la demo automática |

Menú de la terminal:

```
[1] Votación automática (ejemplo: 5 Sí, 3 No, 1 nulo, 1 abstención)
[2] Votación interactiva (tú rellenas cada papeleta)
[3] Interfaz gráfica (ventana animada)
[4] Ver urna
[5] Ver censo
[6] Ver registro de mensajes cifrados
[7] Ver claves Kyber (públicas y privadas)
[0] Salir
```

### Kyber en las dos interfaces (lo que hay que enseñar)

**Claves.** Al empezar cada votación (fase 2) se vacían `claves_publicas.json` y
`datos/claves_kyber/`, y ADMIN, SKGA, RECOGIDA y RECUENTO generan un par **nuevo**. Cada
votante genera el suyo al llegar su turno. Se ven la pública (que va al fichero) y la
**privada** (que se queda en su memoria).

**Cada conversación** (por ejemplo, votante ↔ recogida) empieza con un acuerdo Kyber:

1. El que la abre **lee de `claves_publicas.json`** la clave pública del otro (entrada resaltada).
2. Genera la **clave AES de la conversación en texto plano**.
3. `Kyber.Encapsular(pública del otro)` → secreto `s` + `kem`.
4. Cifra la clave AES con `s` → **la clave en claro se convierte en `K'`**. Viajan `kem` y `K'`, **una vez**.
5. El otro usa **su clave privada** → `Kyber.Desencapsular(privada, kem)` → el mismo `s`.
6. Descifra `K'` con `s` → **la misma clave AES**. Conversación abierta.

Después, **todos los mensajes de esa conversación** (en los dos sentidos) van solo con
AES-GCM y esa clave, sin volver a usar Kyber. Al cerrarla, los dos olvidan la clave.

* **Terminal:** un bloque `┌─ KYBER · X abre conversación con Y` por conversación, y debajo los
  mensajes `✉ … AES_K(TIPO)`. En la pausa entre votos, **[K]** muestra las claves (fichero
  público y pares con la privada) y **[R]** el registro de la red. Opción **7** del menú: lo mismo.
* **Ventana:** el panel *Kyber (ML-KEM-768)* enseña el acuerdo en tres columnas (fichero ·
  quien abre · quien acepta, con su clave privada) y, debajo, la conversación abierta con sus
  mensajes AES. **C** muestra las claves públicas y privadas de todos en cualquier momento;
  **K** alterna Kyber *detallado* / *rápido*.

> La clave AES y el secreto `s` que se ven en pantalla salen de la lógica por el bus de
> eventos solo para poder enseñarlos; **nunca** viajan ni se escriben en
> `registro_canal.log` (hay un test que lo comprueba).

### Carpeta `datos/claves_kyber/` (solo para la exposición)

```
datos/claves_kyber/
├── publicas/<entidad>.txt    misma clave que en claves_publicas.json (1184 B en hex)
└── privadas/<entidad>.txt    clave privada (2400 B en hex)
```

En un sistema real la privada nunca se escribiría en disco. Aquí está solo para poder
enseñarla: **el programa no la lee de ese fichero** (cada entidad usa la de su memoria;
hay un test que cambia el fichero y comprueba que todo sigue funcionando). Se borra y se
vuelve a crear en cada votación.

Controles de la ventana: **C** claves Kyber · **K** Kyber detallado/rápido · **Espacio** pausa · **← / →** velocidad · **1-4** marcan la
papeleta · **A** vota automáticamente al resto · **T** termina la votación · **F11** pantalla
completa · **Esc** menú.

**Pausa entre votos (votación interactiva):** antes de cada voto aparece
`[Enter] Seguir votando · [K] Ver claves Kyber · [R] Ver registro de la red · [C] Ver censo · [U] Ver urna · [0] Terminar la votación`.
Se pueden mirar el fichero de claves, el registro, el censo y la urna tantas veces como se quiera antes de seguir.
Cada votación nueva (opción 1, 2 o la ventana) empieza de cero: se borran el censo,
la urna, los comprobantes y el registro de la anterior.

**Terminar la votación en cualquier momento:** en la ventana, botón *Terminar votación* o
tecla **T** (también dentro de la papeleta); en la terminal, **0** en la pausa entre votos,
**Enter vacío** en la mesa electoral, **0** en la papeleta o **Ctrl+C**. Se pasa directamente al recuento y las
columnas de quien no ha votado salen como abstención (`Votacion.terminar()`).

## Las cuatro fases

1. **Inicialización y censo.** El Administrador lee `recursos/lista_votantes.txt`,
   crea `datos/censo.txt` (marca `-` = no ha votado), genera un **primo p aleatorio** de
   127 bits (`zp.generar_primo`, distinto cada vez que se inicializa el sistema) y publica
   `datos/opciones.json` con ese `p` y unos conjuntos C_Sí y C_No **sorteados para esa
   votación** (tamaño y posición al azar en Z_p, disjuntos y sin el 0): no son predecibles
   y cambian en cada votación. Todas las entidades leen `p` de ese fichero.
2. **Generación y entrega de claves.** Por orden cifrada del Administrador, el SKGA
   genera Kb (32 bytes aleatorios), escribe la fila 1 de la urna (α aleatorios
   distintos) y la fila 2 (`E_Kb(0)` en cada columna), entrega Kb a la recogida por
   una conversación cifrada y la olvida. Antes, el Administrador, como **Entidad
   Certificadora**, genera su propio par Kyber y crea, publica y entrega el del SKGA, la
   recogida y el recuento (a cada votante se lo emite al llegar su turno).
3. **Votación.** Cada votante pide papeleta; la recogida comprueba el censo, le
   asigna una columna libre `h` y un polinomio aleatorio `p(x)` de grado 11 (votantes + 1). El
   votante calcula `p(α_h)`, rellena la papeleta, suma un error `c` elegido al azar
   del conjunto de su opción y envía `p(α_h) + c`. La recogida, en una operación
   atómica, añade su fila, suma `p(α_m)` a la fila 2 y la vuelve a cifrar, y escribe
   la marca `E_Kb(h)` en el censo. El votante verifica su fila en la urna pública.
4. **Apertura y escrutinio.** El Administrador ordena el cierre; la recogida entrega
   Kb al recuento por una conversación cifrada y la olvida. El recuento descifra la fila 2,
   suma cada columna y la diferencia `Σ votos − fila 2` es el error `c` de cada
   votante, que se decodifica en Sí / No / Abstención / Nulo.

## Cómo viaja un mensaje

### Claves Kyber de cada entidad

* Cada entidad (ADMIN, SKGA, RECOGIDA, RECUENTO y cada votante) tiene un par Kyber
  `(pública, privada)` de ML-KEM-768 (`cripto/kyber.py`), **nuevo en cada votación**.
* **No lo genera ella:** se lo crea el Administrador como **Entidad Certificadora**
  (`Administrador.certificar`): genera el par, publica la pública, se lo entrega por un
  canal seguro fuera de la red (`Entidad.recibir_par`) y lo olvida. El Administrador solo
  guarda su propio par (`generar_par_propio`). A quien no está en el censo no le emite par.
* La **privada** se queda en la memoria de la entidad (copia de exposición en `datos/claves_kyber/`).
* La **pública** está en `datos/claves_publicas.json` (`almacenamiento/claves_publicas.py`):
  `{"ADMIN": "<hex>", "SKGA": "<hex>", …}`. Solo la escribe la Entidad Certificadora.

### Conversación (`entidades/entidad.py` + `cripto/sobres.py`)

```
QUIEN ABRE (conectar)                              QUIEN ACEPTA (aceptar_conexion)
pk = claves_publicas.json[otro]
K  = clave AES nueva (texto plano)
(s, kem) = Kyber.encapsular(pk)
K' = AES_s(K)                 ── {kem, K'} ──▶     s = Kyber.desencapsular(su privada, kem)
                                                   K = AES⁻¹_s(K')
──────────── a partir de aquí, solo AES con K (en los dos sentidos) ────────────
cifrado = AES_K({tipo, datos})  ── sobre ──▶       {tipo, datos} = AES⁻¹_K(cifrado)
```

Acuerdo (una vez por conversación):

```json
{"emisor": "21234567R", "receptor": "RECOGIDA",
 "kem": "x/gTnIfI…bZXexk= (1088 bytes en Base64)",
 "clave": "jV46JuAk…nCrRPF (clave AES cifrada con s, Base64)"}
```

Mensaje (cada vez):

```json
{"emisor": "21234567R", "receptor": "RECOGIDA", "seq": 2, "cifrado": "CjYtHIHD…eu1uQ=="}
```

> **Por qué la pública cifra y la privada descifra.** Kyber es un mecanismo de
> encapsulado de claves (KEM): solo funciona en ese sentido. Con la pública del otro
> cualquiera puede encapsular un secreto para él, y solo él lo recupera con su privada.
> "Cifrar con la privada y descifrar con la pública" no daría confidencialidad (la pública la
> tiene todo el mundo); eso sería una **firma digital** (por ejemplo ML-DSA / Dilithium).

Se rechazan acuerdos manipulados o dirigidos a otro (un `kem` alterado da otro secreto y falla
la etiqueta GCM de `K'`) y sobres manipulados, reenviados (`seq` repetido) o dirigidos a otro.
`datos/registro_canal.log` guarda exactamente lo que viaja: los acuerdos (`kem` y `K'`) y los
sobres (datos cifrados).

## Versión web

`web/navegador.py` abre la misma ventana de pygame dentro de un `<canvas>`, con Python compilado a
WebAssembly (Pyodide). El navegador no tiene hilos, así que `web/puente_web.py` ejecuta la votación
a pasos. `python web/prueba.py` comprueba que llega a los mismos resultados.

## Pruebas

```bash
python -m pytest            # 182 pruebas
python -m pytest -k fraude  # por palabra en el nombre
python -m unittest discover tests
```

| Fichero | Qué prueba |
|---|---|
| `tests/test_aes.py` | AES-GCM, claves, acuerdo Kyber de la clave AES, sobres, mensajería entre entidades y registro |
| `tests/test_kyber.py` | ML-KEM-768, fichero de claves públicas, carpeta de la exposición, un solo acuerdo Kyber por conversación, claves nuevas en cada votación, sin Diffie-Hellman, eventos y terminal |
| `tests/test_polinomio.py` | Z_p, polinomios y la cancelación de la fila 2 |
| `tests/test_censo_urna.py` | Lista de votantes, censo, urna, permisos y codificación |
| `tests/test_votacion_completa.py` | Las cuatro fases: resultado conocido, rechazos, operación atómica, reinicio, registro cifrado y orquestador |
| `tests/test_interfaz_grafica.py` | La ventana sin pantalla: llega al mismo resultado y la papeleta entrega la opción |

## Estructura

```
urna-electronica/
├── main.py                 Punto de entrada (menú, --auto, --gui)
├── config.py               Parámetros comunes
├── proceso/
│   ├── votacion.py         Orquestador de las fases (lo usan las dos interfaces)
│   └── eventos.py          Bus de eventos: la lógica avisa y las interfaces muestran
├── entidades/
│   ├── entidad.py          Base: par Kyber, acuerdo de la clave AES y cifrado/descifrado de sobres
│   ├── administrador.py    Lista de votantes, censo, opciones y órdenes
│   ├── skga.py             Genera Kb e inicializa la urna
│   ├── recogida.py         Papeletas, columnas y registro atómico del voto
│   ├── recuento.py         Descifrado de la fila 2 y escrutinio
│   └── votante.py          Pide papeleta, calcula su voto y verifica su fila
├── cripto/                 aes.py, claves.py, kyber.py, sobres.py
├── matematicas/            zp.py, polinomio.py, codificacion.py
├── almacenamiento/         censo.py, urna.py, claves_publicas.py, comun.py (ficheros y permisos)
├── interfaz/
│   ├── consola.py          Menús, tablas y narrador de la terminal
│   ├── registro.py         registro_canal.log
│   └── grafica/            Ventana: app, escena, director, papeleta, iconos, estilo, puente
├── recursos/lista_votantes.txt
├── datos/                  Se genera al votar (censo.txt, urna.txt, claves_publicas.json, claves_kyber/, comprobantes/…)
├── web/                    Versión para el navegador (Pyodide): mismo código, sin hilos
└── tests/
```

### Una sola lógica, dos interfaces

```
              ┌──────────────────────────┐
              │  proceso/votacion.py     │  ← misma secuencia de llamadas
              │  entidades/ cripto/ …    │
              └────────────┬─────────────┘
                           │ eventos.emitir(...)
              ┌────────────┴─────────────┐
     interfaz/consola.Narrador     interfaz/grafica (hilo + cola → animaciones)
```

La ventana ejecuta `Votacion` en un hilo y solo **dibuja** los eventos que emite la
lógica; cuando un votante necesita elegir, la lógica llama a una función de
elección que en la terminal lee del teclado y en la ventana abre la papeleta.

## Ejemplo de votación (terminal)

```
FASE 3 · VOTACIÓN
  VOTANTE   Antonio López (21234567R)
  ADMIN     🏛 Entidad Certificadora genera el par Kyber de Antonio López:
               pública 07a640c409504fd83136…b0993e63fc74b74e3d3 (1184 B) → la publica en claves_publicas.json
               privada fea631bc1c1fe021634f…1f23dc41acfdafb4204 (2400 B) → es de 21234567R: el ADMIN no se la queda
               ✉ entrega el par a 21234567R por un canal seguro (fuera de la red: no pasa por registro_canal.log)
  21234567R guarda su par: la privada solo en su memoria (ficheros: datos/claves_kyber/publicas/21234567R.txt y …/privadas/21234567R.txt)
  ADMIN     olvida el par de 21234567R: solo conserva el suyo

            ┌─ KYBER · 21234567R abre conversación con RECOGIDA: acuerdan la clave AES ───
            │ ① 21234567R abre claves_publicas.json y lee la clave pública de RECOGIDA:
            │      claves_publicas.json = { ADMIN, SKGA, ▶RECOGIDA◀, RECUENTO, +1 votante }
            │ ② genera la clave AES de la conversación, EN TEXTO PLANO:
            │      K_AES = b768989536a72e9a5e23f3a46f025c5da79b24aa01406c976ecb8d77f8f3e910
            │ ③ Kyber.Encapsular(pública de RECOGIDA) → secreto compartido s y su cifrado kem
            │ ④ cifra K_AES con s (AES-256-GCM) → la clave AES pasa a ir cifrada:
            │      b768989536a7…d77f8f3e910  ══▶  K' = jV46JuAkIrOIaMBxBO0X8UCWEpiB6wts…
            │ ✉ viaja por la red UNA sola vez: kem + K'   (K_AES y s NO viajan)
            │ ⑤ RECOGIDA usa SU CLAVE PRIVADA (solo en su memoria):
            │      privada = 47473cbef5bb457a108e46320a42b4…40a97511ded7f283b97a71ccd02f7 (2400 B)
            │      Kyber.Desencapsular(privada, kem) → s = 0b610ee5… ✔ el mismo secreto
            │ ⑥ descifra K' con s → K_AES = b768989536a7… ✔ la misma clave
            └─ conversación 21234567R ↔ RECOGIDA abierta: todos sus mensajes van con AES y K_AES, sin volver a usar Kyber
            ✉ 21234567R → RECOGIDA seq=1  AES_K(PETICION_PAPELETA) = Mi3rq3CC2A7…Va/DhBUFwk  ⇒ descifrado con K_AES ✔
  RECOGIDA  consulta el censo: puede votar
  RECOGIDA  genera p(x) de grado 11: 871915…75904 + 806475…03904·x + …
            ✉ RECOGIDA → 21234567R seq=1  AES_K(PAPELETA) = I0exCB/pnO9…KV6UkZDCZa  ⇒ descifrado con K_AES ✔
  VOTANTE   resuelve p(α_2) = 11521439190…7793799861
  VOTANTE   elige Sí: error c = 145549660…41702484 (dentro de C_Sí)
  VOTANTE   envía p(α_h) + c = 11521439190…7793971541
  RECOGIDA  guarda la fila 3 y vuelve a cifrar la fila 2 (o8GrsJ7T…1uAmV3U …)
  VOTANTE   verifica su fila en la urna ✔
…
ESCRUTINIO
  1:NULO  2:NO  3:NO  4:NO  5:SI  6:SI  7:SI  8:SI  9:ABSTENCION  10:SI
  SI          ███████████████                5
  NO          █████████                      3
  ABSTENCION  ███                            1
  NULO        ███                            1
  GANA EL SÍ
```
