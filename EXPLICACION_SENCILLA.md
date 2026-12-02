# PQC-Bench TLS 1.3 explicado de forma sencilla

Guía para contar, sin tecnicismos, qué se construyó, cómo funciona y qué encontramos. Sirve como apoyo para una exposición o para explicárselo a alguien que no es del área.

Cubre los dos avances de la implementación:

- **Primer entregable:** el laboratorio y los 8 experimentos.
- **Segundo entregable:** las pruebas estadísticas, la repetición de campañas, la separación de procesadores y el escenario de control.

**Cómo leer esta guía:**

- Para entender **qué hace el proyecto**: secciones 1 a 3.
- Para entender **cómo funciona por dentro**: la 4 (escenario, experimento, ronda y campaña), la 5 (el recorrido completo, paso a paso) y la 6 (qué hay en cada carpeta y archivo).
- Para entender **por qué los resultados son confiables y qué dicen**: secciones 7 a 9.
- Para **exponerlo**: secciones 12 y 13.

---

## 1. ¿Cuál es el problema?

Cada vez que entras a una página con candado (tu banco, tu correo), tu celular y el servidor hacen primero un **saludo secreto**: se ponen de acuerdo en una clave que solo ellos conocen, y con ella cifran todo lo demás. Ese saludo se llama *handshake*.

Hoy ese saludo usa matemáticas que una **computadora cuántica** del futuro podría romper. Lo preocupante es que un atacante puede **guardar hoy** el tráfico cifrado y **descifrarlo años después**, cuando tenga esa computadora. Por eso ya existe un saludo nuevo, llamado **híbrido postcuántico**, que combina el método de siempre con uno resistente a computadoras cuánticas.

La duda es que el saludo nuevo es **más pesado**: manda unas 3 veces más datos. Entonces:

> **¿Cuánto más lenta se vuelve la conexión con el saludo nuevo, sobre todo en redes malas como las móviles?**

Eso es lo que este proyecto mide.

---

## 2. ¿Qué construimos?

Construimos un **laboratorio automático dentro de la computadora**. En lugar de usar servidores y celulares reales, que serían caros y difíciles de controlar, creamos todo con **contenedores**: pequeñas "computadoras virtuales" que se encienden con un solo comando.

Una forma fácil de imaginarlo:

| Pieza del laboratorio | Analogía | Qué hace |
|---|---|---|
| **Servidor** (`pqc-server`) | Una tienda con dos puertas | La puerta 4433 atiende con el saludo **clásico**. La puerta 4434 atiende con el saludo **híbrido postcuántico**. |
| **Cliente** (`pqc-client-orchestrator`) | Un grupo de 100 clientes que llegan a la tienda a la vez | Simula a 100 personas conectándose al mismo tiempo y mide cuánto tarda cada saludo. |
| **Simulador de red** (`network_shaper.py`) | El "clima" de la calle entre los clientes y la tienda | Hace que la red sea lenta, que se pierdan paquetes o que los paquetes sean más pequeños, como en una red móvil mala o una VPN. |
| **Generador de carga** (`load_runner.py`) | El cronómetro | Lanza las 100 conexiones a la vez, cronometra cada una y anota si salió bien o falló. |
| **Juez estadístico** (`stats_tests.py`) | El árbitro | Decide si la diferencia entre los dos saludos es real o pudo ser casualidad. |
| **Graficador** (`analytics_plotter.py`) | El que arma el informe | Convierte las mediciones en gráficos y tablas listos para el artículo. |
| **Página de resultados** (`dashboard.py`) | El tablero de la tienda | Una página web que se abre con doble clic y permite comparar los dos saludos tipo por tipo de red, con gráficos en los que puedes pasar el cursor. |
| **Archivo de escenarios** (`scenarios_config.json`) | La receta del experimento | Dice qué tipos de red probar y con qué valores. Cambiando este archivo, el experimento se puede repetir con datos de otro país. |

Todo se ejecuta con **un solo comando**:

- `make bench`: una campaña de 8 experimentos, en unos 2 minutos.
- `make bench-full`: 3 campañas con control y estadística, en unos 6 minutos.

---

## 3. ¿Qué probamos?

Probamos los **2 tipos de saludo** en **4 tipos de red**, es decir, **8 experimentos**, más un **escenario de control**:

| Tipo de red | Cómo es | Por qué la elegimos |
|---|---|---|
| Red perfecta | Sin retraso ni pérdidas | Para ver solo el costo del cálculo extra |
| 4G normal en Perú | 50 ms de retraso, 1 % de paquetes perdidos | Basada en los datos oficiales de OSIPTEL 2026 |
| Red móvil mala | 150 ms de retraso, 5 % de paquetes perdidos | Para ver qué pasa cuando la señal es pésima |
| Red con VPN | 50 ms de retraso, paquetes más pequeños (1280 bytes) | Las VPN achican los paquetes y el saludo pesado se tiene que partir en más pedazos |
| **Control** *(nuevo)* | Igual que la VPN, pero con paquetes normales (1500 bytes) | Para comparar "manzanas con manzanas": la única diferencia con la fila anterior es el tamaño del paquete |

En cada experimento se hacen **5 rondas de 100 conexiones simultáneas**, es decir, **500 saludos**. La campaña oficial tiene **4 000 saludos**, y con el control y las 3 repeticiones se midieron **15 000** en total. La siguiente sección explica qué es cada una de estas palabras.

---

## 4. Las palabras clave: escenario, experimento, ronda y campaña

Son cuatro niveles, uno dentro del otro. Es fácil confundirlos, sobre todo "escenario" y "campaña":

| Palabra | Qué es | Cuántos hay | Ejemplo |
|---|---|---|---|
| **Escenario** | Un **tipo de red** simulado: cuánto retraso, cuántas pérdidas y qué tamaño de paquete | 5 (4 + el control) | "Red móvil mala": 150 ms y 5 % de pérdida |
| **Experimento** | Un escenario medido con **un solo** método de saludo | 10 (5 escenarios × 2 métodos) | EXP_06 = red móvil mala con saludo híbrido |
| **Ronda** | **100 conexiones lanzadas a la vez** dentro de un experimento | 5 por experimento | La ronda 3 del EXP_06 |
| **Campaña** | **Pasar una vez por todos los experimentos**, de principio a fin | 3 con `make bench-full` | La campaña 2 se guarda en `output/replicas/R02` |

Dicho de otra forma: un escenario es *dónde* se mide, un experimento es *qué* se mide, una ronda es *una tanda* de mediciones y una campaña es *la prueba completa*. Repetir la campaña 3 veces es como tomar el mismo examen tres días distintos: si la nota se mantiene, no fue suerte.

Así se ve una ejecución de `make bench-full`:

```
make bench-full
├── Campaña 1  → se guarda en output/
│   ├── Escenario "Red perfecta (LAN)"
│   │   ├── EXP_01  clásico  → 5 rondas × 100 conexiones = 500 saludos
│   │   └── EXP_02  híbrido  → 5 rondas × 100 conexiones = 500 saludos
│   ├── Escenario "4G típico"            → EXP_03 (clásico), EXP_04 (híbrido)
│   ├── Escenario "Red móvil mala"       → EXP_05 (clásico), EXP_06 (híbrido)
│   ├── Escenario "VPN, paquete 1280"    → EXP_07 (clásico), EXP_08 (híbrido)
│   └── Escenario "Control, paquete 1500"→ EXP_09 (clásico), EXP_10 (híbrido)
├── Campaña 2  → output/replicas/R02   (mismo contenido, pero mide primero el híbrido)
└── Campaña 3  → output/replicas/R03   (mismo orden que la campaña 1)
```

Las cuentas:

| Comando | Campañas | Experimentos por campaña | Saludos medidos |
|---|---|---|---|
| `make exp EXP=EXP_06` | 1 | 1 | 500 |
| `make bench` | 1 | 8 (sin control) | 4 000 |
| `make bench-full` | 3 | 10 (con control) | 3 × 10 × 500 = **15 000** |

Antes de cada experimento se hacen además 10 conexiones de calentamiento, que no se cuentan.

> **¿Cuál campaña se usa en el artículo?** Las figuras y las pruebas estadísticas usan la **campaña 1** (`output/`), que sigue el formato del contrato técnico. Las campañas 2 y 3 sirven para comprobar que el resultado se repite: aparecen en la `fig4`, en `campaign_stability.csv` y en el gráfico "¿Se repite en cada campaña?" de la página de resultados.

---

## 5. El recorrido completo: cómo trabajan juntas las piezas

### Las dos "computadoras" del laboratorio

```
┌──────────────────────────── tu laptop (Docker) ────────────────────────────┐
│                                                                            │
│   pqc-client-orchestrator                       pqc-server                 │
│   (el cliente, 172.28.0.20)                     (el servidor, 172.28.0.10) │
│   núcleos 2, 3, 6, 7                            núcleos 0, 1, 4, 5         │
│                                                                            │
│   Programas de bench/  ── red con "clima" ──►   puerta 4433: clásico       │
│   (Python)                simulado              puerta 4434: híbrido       │
│        │                                        (nginx + OpenSSL 3.5.9)    │
│        ▼                                                                   │
│   /app = la carpeta del repositorio                                        │
└────────┼───────────────────────────────────────────────────────────────────┘
         ▼
   pqc-bench-tls13/output/  ← los resultados aparecen aquí, en tu carpeta
```

- **Docker** levanta las dos "computadoras virtuales" (contenedores) dentro de tu laptop y las conecta con una **red privada** solo para ellas.
- El **servidor** solo atiende: no sabe que lo están midiendo.
- El **cliente** hace todo el trabajo: cambia el clima de la red, lanza las conexiones, cronometra y guarda los resultados.
- El clima de la red se aplica en la tarjeta de red del cliente. Por eso el cliente tiene un permiso especial (`NET_ADMIN`) para modificarla.
- La carpeta del repositorio está **compartida** con el cliente (dentro se ve como `/app`). Por eso lo que el cliente guarda aparece directamente en tu carpeta `output/`, sin copiar nada.

### Paso a paso: qué pasa cuando escribes `make bench-full`

```
 Tú: make bench-full
   │
   ▼
 Makefile ──► enciende el laboratorio (docker compose) y ejecuta dentro del cliente:
   │
   ▼
 run_experiments.py  (el director de orquesta)
   │  lee la receta config/scenarios_config.json (a través de config.py)
   │
   │  por cada campaña (1, 2, 3) y cada experimento (EXP_01 … EXP_10):
   │    ① network_shaper.py → pone el clima de red y lo verifica → network_state.json
   │    ② load_runner.py    → revisa, calienta y lanza 5 rondas de 100 conexiones
   │                          → raw/EXP_XX_raw.csv  y  manifests/EXP_XX_manifest.json
   │
   ├─► al final, siempre: network_shaper.py deja la red normal
   ├─► analytics_plotter.py (usa stats_tests.py) → figures/*.png y tablas *.csv
   └─► dashboard.py (usa dashboard_template.html) → dashboard.html
```

En detalle:

1. **Encender el laboratorio.** El `Makefile` llama a `docker compose`, que lee `docker-compose.yml`. La primera vez construye las dos imágenes siguiendo sus recetas (`server/Dockerfile` y `client/Dockerfile`), lo que tarda varios minutos porque compila OpenSSL. Las veces siguientes reutiliza lo construido.
2. **Leer la receta.** `run_experiments.py` pide a `config.py` que lea y revise `config/scenarios_config.json`. Si la receta tiene un error, por ejemplo un experimento con la puerta equivocada, se detiene antes de empezar.
3. **Preparar la campaña.** Decide el orden de los experimentos (en las campañas pares mide primero el híbrido), escribe `campaign.json` con ese orden y avisa si la laptop está con batería o muy ocupada.
4. **Poner el clima de la red.** Para cada experimento, `network_shaper.py` aplica el retraso, la pérdida y el tamaño de paquete del escenario. Luego **lee la red de vuelta** para confirmar que quedó como se pidió y lo anota en `network_state.json` con el estado `READY`. Si no coincide, anota `INVALID_ENV` y la campaña se detiene.
5. **Medir.** `load_runner.py` hace primero sus controles: el clima está `READY`, el servidor responde, se usa el saludo correcto, la puerta equivocada lo rechaza y el servidor no entrega pases de sesión. Luego hace 10 conexiones de calentamiento y las 5 rondas de 100 conexiones simultáneas contra el servidor. Cada conexión se guarda como una fila del archivo crudo `raw/EXP_XX_raw.csv`. Al final escribe el resumen `manifests/EXP_XX_manifest.json`, con las condiciones del equipo.
6. **Repetir.** Los pasos 4 y 5 se repiten para los 10 experimentos. Después la campaña completa se repite dos veces más, en `output/replicas/R02` y `R03`, con una pausa de 5 segundos entre campañas.
7. **Dejar la red como estaba.** Al terminar, aunque haya un error o lo detengas con Ctrl+C, `network_shaper.py` quita el clima simulado.
8. **Analizar.** `analytics_plotter.py` lee los archivos crudos y los resúmenes, pide a `stats_tests.py` las pruebas estadísticas y genera las figuras y las tablas del artículo en `output/figures/`.
9. **Armar la página.** `dashboard.py` junta todo lo anterior y lo mete dentro de la plantilla `dashboard_template.html`, creando `output/dashboard.html`.
10. **Devolver los archivos.** Dentro del contenedor todo se crea como administrador. Al final se le devuelven los archivos a tu usuario para que puedas abrirlos y borrarlos con normalidad.

> **Si algo sale mal, no se guarda nada engañoso.** Cualquier control que falle detiene la campaña y deja el motivo en `output/logs/` o en `network_state.json`. Los datos que ya estaban se quedan, pero solo se analizan los experimentos marcados como válidos (`VALID_RUN`).

---

## 6. Mapa del proyecto: qué hay en cada carpeta y archivo

```
pqc-bench-tls13/
├── README.md                  Manual técnico: instalación, comandos y decisiones
├── EXPLICACION_SENCILLA.md    Este documento
├── Makefile                   Atajos: make up, make bench-full, make dashboard…
├── docker-compose.yml         Arma el laboratorio: los 2 contenedores y su red
├── .gitignore                 Qué no se sube a GitHub (resultados y archivos temporales)
│
├── server/                    El servidor (la "tienda con dos puertas")
│   ├── Dockerfile             Receta para construirlo
│   ├── nginx.conf             Configuración de las dos puertas
│   └── openssl-bench.cnf      Reglas de cifrado del servidor
│
├── client/                    El cliente (los 100 usuarios)
│   ├── Dockerfile             Receta para construirlo
│   └── requirements.txt       Bibliotecas de Python que necesita
│
├── config/
│   └── scenarios_config.json  LA RECETA: tipos de red y experimentos
│
├── bench/                     Los programas que hacen el trabajo (Python)
│   ├── config.py              Lee la receta y guarda los valores comunes
│   ├── run_experiments.py     Director de orquesta: ejecuta las campañas
│   ├── network_shaper.py      Pone y verifica el "clima" de la red
│   ├── load_runner.py         Lanza las conexiones y las cronometra
│   ├── stats_tests.py         Pruebas estadísticas (el árbitro)
│   ├── analytics_plotter.py   Figuras y tablas para el artículo
│   ├── dashboard.py           Arma la página interactiva…
│   ├── dashboard_template.html …a partir de este diseño
│   └── mock_telemetry.py      Inventa datos de práctica (marcados como simulados)
│
├── tests/                     Pruebas automáticas del código (24)
│
└── output/                    Resultados (se crean al medir; no se suben a GitHub)
```

### Archivos de la raíz

| Archivo | Para qué sirve | ¿Cuándo lo tocarías? |
|---|---|---|
| `README.md` | Manual técnico completo: requisitos, comandos, salidas, resultados y decisiones de diseño. | Al cambiar algo del proyecto, para documentarlo. |
| `EXPLICACION_SENCILLA.md` | Esta guía en lenguaje sencillo. | Para preparar una exposición. |
| `Makefile` | Atajos para no escribir comandos largos. Por ejemplo, `make bench-full` equivale a un comando `docker compose exec …` de una línea entera. | Casi nunca. |
| `docker-compose.yml` | Define el laboratorio: los dos contenedores, la red privada `pqc_bench_net` con sus direcciones, los núcleos de cada uno, el permiso del cliente para cambiar la red y la carpeta compartida. | Si cambias de computadora y tiene otros núcleos. |
| `.gitignore` | Lista de lo que Git no debe subir: los resultados de `output/` (se conservan solo las carpetas vacías), `output_mock/` y archivos temporales de Python. | Casi nunca. |

### `server/`: el servidor

| Archivo | Para qué sirve |
|---|---|
| `Dockerfile` | Receta del servidor. Descarga y **compila** las piezas con versiones fijas: OpenSSL 3.5.9 (el motor de cifrado, que ya trae el saludo híbrido), liboqs 0.16.0 y oqs-provider 0.12.0 (las bibliotecas postcuánticas de Open Quantum Safe) y nginx 1.28.0 (el servidor web). También crea el certificado con el que el servidor se identifica. Versiones fijas = cualquiera que lo construya obtiene lo mismo. |
| `nginx.conf` | Configura las **dos puertas**. La 4433 solo acepta el saludo clásico (X25519) y la 4434 solo el híbrido (X25519MLKEM768). Ambas usan solo TLS 1.3, el mismo certificado y tienen apagada la reanudación de sesión. |
| `openssl-bench.cnf` | Reglas de OpenSSL para el servidor: carga los módulos de cifrado, exige TLS 1.3 y **no entrega pases de sesión** (`NumTickets = 0`), para que cada saludo sea completo. |

### `client/`: el cliente

| Archivo | Para qué sirve |
|---|---|
| `Dockerfile` | Receta del cliente: Python 3.13, las herramientas para cambiar la red (`tc`, `ip`, `ethtool`), OpenSSL para las comprobaciones y fuentes para los gráficos. Por defecto el contenedor se queda encendido esperando órdenes. |
| `requirements.txt` | Las bibliotecas de Python con versión fija: `numpy` (cálculos), `pandas` (tablas de datos) y `matplotlib` (gráficos). |

### `config/`: la receta

| Archivo | Para qué sirve |
|---|---|
| `scenarios_config.json` | **El único archivo que cambias para probar otras condiciones.** Tiene dos listas: los **5 escenarios** (retraso en ms, pérdida en % y tamaño de paquete en bytes) y los **10 experimentos** (qué escenario, qué método, qué etiqueta de cifrado y qué puerta). Los experimentos EXP_09 y EXP_10 están marcados como control y solo se ejecutan con `make bench-full` o con `--with-control`. |

### `bench/`: los programas

| Archivo | Papel en el flujo | Qué hace |
|---|---|---|
| `config.py` | Lo usan todos | Lee y valida la receta y guarda los valores comunes: 100 usuarios a la vez, 5 rondas, 10 conexiones de calentamiento, 3 000 ms de límite, qué puerta corresponde a cada método, las columnas de los CSV y dónde se guarda cada resultado. |
| `run_experiments.py` | Paso 1, el que arranca todo | Director de orquesta. Decide qué experimentos y en qué orden, llama al simulador de red y al cronómetro para cada uno, repite las campañas, siempre deja la red como estaba y, al final, llama al graficador y a la página. |
| `network_shaper.py` | Antes de cada experimento | Aplica el clima de red con las herramientas de Linux (`tc netem` para retraso y pérdida, `ip link` para el tamaño de paquete). La pérdida se aplica en ida y vuelta. Después **verifica** lo aplicado y escribe `network_state.json`. También se puede usar solo: `--reset` deja la red normal y `--dry-run` muestra qué haría sin tocar nada. |
| `load_runner.py` | Durante cada experimento | Hace los controles previos, el calentamiento y las 5 rondas de 100 conexiones simultáneas (las 100 arrancan a la vez, como en una carrera). De cada conexión mide el tiempo del saludo, el tiempo de conexión, los bytes enviados y recibidos, los paquetes y si hubo reenvíos. Anota también las condiciones del equipo. |
| `stats_tests.py` | Lo usan el graficador y la página | Las pruebas estadísticas: Mann-Whitney (¿un método tarda más?), tamaño del efecto, intervalos de confianza por *bootstrap* (remuestreo), Fisher (¿falla más?) y la corrección de Holm. No se ejecuta solo. |
| `analytics_plotter.py` | Después de medir | Lee los resultados válidos y genera las 4 figuras PNG en calidad de publicación (300 dpi) y las tablas CSV para el artículo. |
| `dashboard.py` | Después de medir | Junta resúmenes, datos crudos, pruebas y campañas en un único HTML que funciona sin Internet. |
| `dashboard_template.html` | Lo usa `dashboard.py` | El diseño de la página: colores, gráficos, textos del veredicto y modo claro/oscuro. Los datos se insertan en un hueco reservado. |
| `mock_telemetry.py` | Solo para practicar | Inventa resultados con la misma forma que los reales para probar gráficos y página sin encender Docker (`make mock`, que guarda en `output_mock/`). Todo lo que genera sale marcado como **simulado**. |

### `tests/`: pruebas automáticas

Son pequeños programas que revisan que el código haga lo que debe. Se ejecutan con `make test` (en tu laptop) o `make test-docker` (dentro del contenedor). No necesitan el laboratorio encendido ni tocan la red real.

| Archivo | Qué revisa |
|---|---|
| `conftest.py` | Preparación común: le dice a las pruebas dónde están los programas de `bench/`. |
| `test_config.py` | Que la receta coincide con el contrato técnico, que un experimento desconocido o una puerta equivocada se rechazan, que el control solo corre si se pide y que el orden se alterna entre campañas. |
| `test_network_shaper.py` | Que los comandos de red que se arman son los correctos (pérdida en ambos sentidos, sin pérdida no se usa el desvío) y que se lee bien lo aplicado. |
| `test_load_runner.py` | Los cálculos del cronómetro: percentiles, que solo se promedian las conexiones exitosas, la clasificación de fallos, la lectura de datos TCP, el formato del CSV y que un clima incorrecto se detecta. |
| `test_stats.py` | Que nuestras pruebas estadísticas dan lo mismo que la biblioteca científica de referencia (SciPy). |
| `test_pipeline_mock.py` | El recorrido completo con datos simulados, desde los datos hasta las figuras y tablas, y que los experimentos inválidos se ignoran. |
| `test_dashboard.py` | Que la página se genera y que ningún texto de los datos puede romperla. |

### `output/`: los resultados

Se llena al medir. No se sube a GitHub porque cada laptop produce sus propios resultados.

| Ruta | Qué contiene | Cómo leerlo |
|---|---|---|
| `campaign.json` | Datos de la campaña: identificador, número de campaña, orden de los experimentos y estado de la batería. | Lo comparten las 3 campañas de una misma ejecución. Así se sabe que van juntas. |
| `network_state.json` | El último clima aplicado y su estado: `READY`, `INVALID_ENV` o `RESET` (red normal). | Al final de una campaña debe decir `RESET`. |
| `raw/EXP_XX_raw.csv` | **Datos crudos**: 500 filas por experimento, una por conexión, con la ronda, el usuario, el resultado (`HANDSHAKE_OK`, `TIMEOUT`…), el tiempo en ms, los bytes y los paquetes. | Se abre con Excel o LibreOffice. |
| `manifests/EXP_XX_manifest.json` | **Resumen** de cada experimento: tiempos típico (p50), lento (p95) y muy lento (p99), cuántas conexiones salieron bien, peso del saludo, variación entre rondas, controles previos y condiciones del equipo. | Solo los que dicen `VALID_RUN` se usan en el análisis. |
| `logs/` | Motivo de la detención cuando algo falla (`EXP_XX_invalid_env.json`). | Vacío si todo salió bien. |
| `figures/fig1…fig4.png` | Las 4 figuras del artículo. | `fig1` tiempos, `fig2` tamaño de paquete, `fig3` fallos, `fig4` campañas. |
| `figures/summary_table_ieee.csv` | La tabla resumen para el artículo. | Una fila por tipo de red (incluido el control). |
| `figures/statistical_tests.csv` | El veredicto estadístico por tipo de red. | Columnas "Latencia distinta" y "Fallos distintos": `True` = diferencia real. |
| `figures/campaign_stability.csv` | Cuánto cambió la diferencia entre campañas. | Si las 3 campañas muestran al híbrido más lento, la tendencia es firme. |
| `replicas/R02/`, `replicas/R03/` | Las campañas 2 y 3, con su propio `raw/`, `manifests/` y `campaign.json`. | Mismo formato que la campaña 1. |
| `dashboard.html` | La página interactiva. | Doble clic. |

---

## 7. ¿Cómo nos aseguramos de que la medición sea justa?

Esta es la parte que da credibilidad al trabajo. Antes de medir, el laboratorio revisa que todo esté bien. Si algo falla, **se detiene y no guarda nada**, para no producir datos engañosos. A esto le llamamos **"fallar rápido"**.

Los controles más importantes, en palabras simples:

1. **Comprobar el "clima" de la red.** El simulador aplica el escenario y luego lo verifica. Si la red no quedó exactamente como se pidió, no se mide.
2. **Una sola forma de saludar por prueba.** Descubrimos que, por defecto, el cliente mandaba **las dos llaves** (la clásica y la nueva) en cada saludo. Eso hacía que lo que el cliente enviaba en el saludo "clásico" pesara 5 veces más de lo que debía (1 536 bytes en lugar de 302). Lo corregimos, y además el sistema lo verifica: intenta entrar por la puerta equivocada y **debe ser rechazado**. Si entra, la prueba se cancela.
3. **Siempre un saludo completo.** Los navegadores guardan un "pase" para saludar más rápido la próxima vez (*session ticket*). Si lo dejábamos activo, las mediciones saldrían artificialmente rápidas. Lo desactivamos en ambos lados, y el sistema comprueba que el servidor no entregue esos pases.
4. **Misma identificación en ambas puertas.** El servidor se identifica con el mismo certificado en las dos puertas. Así, la única diferencia entre ambas pruebas es el tipo de saludo.
5. **Calentamiento.** Antes de medir se hacen 10 conexiones de práctica, como calentar un motor.
6. **Límite de espera.** Si un saludo tarda más de 3 segundos, se cuenta como **fallido**, como cuando una página "se queda cargando".
7. **Mismas versiones en ambos lados.** Cliente y servidor usan la misma versión de la biblioteca de cifrado (OpenSSL 3.5.9), con el soporte postcuántico de Open Quantum Safe.

**Lo que se agregó en el segundo entregable:**

8. **Cada uno con su propio procesador.** Antes, los 100 clientes simulados y el servidor se peleaban por el mismo procesador, como dos personas cocinando en la misma hornilla. Ahora cada uno tiene **sus propios núcleos** y no se estorban.
9. **Repetir todo 3 veces.** Un solo resultado puede ser suerte. Si la misma tendencia aparece en las 3 campañas, es confiable.
10. **Turnarse el orden.** Si siempre se mide primero el clásico, y la laptop se calienta o se cansa con el tiempo, el segundo saldría perjudicado. Por eso en una campaña va primero el clásico y en la siguiente primero el híbrido, **como lanzar la moneda alternando quién empieza**.
11. **Anotar las condiciones del equipo.** Cada resultado guarda qué procesador se usó, cuánta memoria había, qué tan ocupada estaba la computadora y **si estaba enchufada o con batería**. El sistema avisa si se mide con batería, porque así el procesador cambia de velocidad.

---

## 8. ¿Cómo sabemos si una diferencia es real o casualidad?

Imagina que lanzas dos monedas 10 veces y una sale cara 6 veces y la otra 5. ¿Una está "cargada"? Probablemente no: es azar. Pero si una sale cara 600 de 1000 veces, ya es sospechoso.

Con las latencias pasa lo mismo. Por eso usamos **pruebas estadísticas**, que responden preguntas simples:

| Pregunta | Prueba que la responde | Cómo se lee |
|---|---|---|
| ¿Un método tarda realmente más que el otro? | Mann-Whitney | Si el valor **p** es menor que 0.05, la diferencia es real (menos de 5 % de probabilidad de ser azar) |
| ¿Qué tan grande es esa diferencia? | Tamaño del efecto | Despreciable, pequeño, mediano o grande |
| ¿Entre qué valores está la diferencia verdadera? | Intervalo de confianza | "Entre +2 % y +13 %". Si el rango incluye el 0, no podemos asegurar que haya diferencia |
| ¿Un método falla más que el otro? | Prueba de Fisher | Igual que arriba: p < 0.05 significa diferencia real |

Además se aplica una **corrección** (Holm), porque al hacer muchas pruebas a la vez es más fácil "encontrar" diferencias por casualidad.

> **Detalle honesto:** con 500 mediciones, las pruebas detectan hasta diferencias de pocas milésimas de segundo, que podrían deberse al estado de la laptop. Por eso exigimos dos cosas: que la prueba diga "real" **y** que la diferencia aparezca en las 3 campañas.

---

## 9. ¿Qué encontramos?

| Tipo de red | Saludo clásico | Saludo híbrido | Diferencia | ¿En las 3 campañas? | ¿Es real? | ¿Falla más el híbrido? |
|---|---|---|---|---|---|---|
| Red perfecta | 59 ms | 90 ms | +32 ms (+54 %) | Sí, entre +20 % y +54 % | Sí (mediano) | No (0 fallos) |
| 4G normal | 85 ms | 97 ms | +11 ms (+13 %) | Sí, entre +4 % y +14 % | Sí (pequeño) | No (0 fallos) |
| Red móvil mala | 179 ms | 192 ms | +13 ms (+7 %) | Sí, entre +1 % y +7 % | Sí (pequeño) | **No** (3 contra 1) |
| Red con VPN | 91 ms | 98 ms | +7 ms (+7 %) | Sí, entre +7 % y +10 % | Sí (pequeño) | No (0 fallos) |
| Control (paquetes normales) | 91 ms | 89 ms | casi igual | No siempre (−2 % a +8 %) | No | No (0 fallos) |

*ms = milésimas de segundo. Un parpadeo dura entre 100 y 400 ms. Los tiempos son los del usuario típico (la mediana).*

**En palabras simples:**

- **El saludo nuevo es unas 3 veces más pesado** (≈ 3 350 bytes frente a ≈ 1 090) y **sí es un poco más lento**: las pruebas lo confirman en las 4 redes principales.
- **Donde más se nota es en la red perfecta**, porque ahí no hay nada más que esperar y solo pesa el cálculo extra. Aun así son unas 20 a 30 milésimas de segundo, imperceptibles para una persona.
- **En redes malas la diferencia se achica** (1 % a 7 %), porque lo que hace lenta la conexión es la mala señal, no el tipo de cifrado.
- **El híbrido no falla más.** En la red móvil mala hubo 3 fallos con el clásico y 1 con el híbrido. La prueba dice que esa diferencia es azar.
- **El tamaño del paquete sí importa, pero poco.** Con paquetes normales el híbrido es casi igual de rápido que el clásico (+3 % en promedio). Con paquetes de VPN se parte en más pedazos (11 en lugar de 9) y la desventaja sube a +8 %, unas 7 milésimas de segundo.

**¿Se cumple la hipótesis del artículo?**

| Lo que decía la hipótesis | Lo que encontramos |
|---|---|
| En red ideal el costo extra es "marginal" | **En parte.** Es real y el porcentaje no es chico (+20 % a +54 %), pero son milésimas de segundo |
| En red móvil mala el híbrido empeora mucho a los usuarios más lentos | **No.** Para el 5 % más lento, la diferencia (+2 %) no es real según la estadística |
| En red móvil mala el híbrido falla más | **No.** 3 fallos contra 1, sin diferencia real |
| Con VPN la fragmentación empeora mucho la conexión | **Solo un poco.** El efecto es real pero pequeño (+6 % en los más lentos) |

**Conclusión:** pasarse hoy al cifrado postcuántico **cuesta poco en velocidad** (milésimas de segundo) y **no hace que las conexiones fallen más**, incluso en redes móviles peruanas. A cambio, protege la información contra ataques futuros. Que parte de la hipótesis no se cumpla **también es un resultado válido**: es una buena noticia para quien quiera migrar.

> **Ojo:** estas mediciones se hicieron con la laptop **a batería y en modo ahorro**, y eso hace variar sobre todo la red perfecta (entre +20 % y +54 %). Para el artículo final conviene repetir `make bench-full` con el cargador conectado y el modo "Rendimiento". Esperamos que la tendencia sea la misma, aunque con menos variación.

---

## 10. ¿Qué se entregó?

**Primer entregable:**

- ✅ El laboratorio completo, que se levanta con un comando.
- ✅ Los 8 experimentos funcionando de forma automática.
- ✅ Los controles de calidad (fallar rápido, una sola llave, sin pases de sesión).
- ✅ Los resultados guardados en archivos ordenados: datos crudos (`raw`), resúmenes (`manifests`) y gráficos (`figures`).
- ✅ Gráficos en calidad de publicación (300 dpi) y una tabla lista para el artículo.
- ✅ Un modo de **datos simulados** para practicar con los gráficos sin encender el laboratorio. Esos gráficos salen con la marca "DATOS SIMULADOS".

**Segundo entregable:**

- ✅ **Pruebas estadísticas** que dicen si cada diferencia es real o casualidad (`statistical_tests.csv`).
- ✅ **Procesadores separados** para el servidor y los clientes.
- ✅ **Repetición automática** de la campaña (3 veces, turnándose el orden) y una tabla y un gráfico que muestran cuánto varía el resultado (`campaign_stability.csv`, `fig4`).
- ✅ **Escenario de control** para aislar el efecto del tamaño del paquete (VPN), visible en la `fig2`.
- ✅ **Registro de las condiciones del equipo** (procesador, memoria, carga y si estaba enchufado), con avisos si algo puede afectar la medición.
- ✅ **Página interactiva de resultados** (`output/dashboard.html`): eliges el tipo de red y ves en lenguaje sencillo cuánto más lento es el híbrido, si la diferencia es real y si se repitió en cada campaña.
- ✅ 24 pruebas automáticas que revisan que el código haga lo que debe, incluida una que compara nuestros cálculos estadísticos con una biblioteca científica de referencia (SciPy).

---

## 11. ¿Qué queda pendiente?

- **La campaña definitiva**, con la laptop enchufada y en modo "Rendimiento" (`make bench-full`). Es un paso de unos 6 minutos y no requiere más código.
- **Actualizar el texto del artículo** con estos resultados: Sección 4, la parte de la hipótesis y mencionar las nuevas pruebas y controles en la Metodología.

---

## 12. Cómo mostrarlo en vivo (demo de 3 minutos)

1. **Encender el laboratorio:**

   ```bash
   make up
   ```

2. **Mostrar las dos puertas** (debe responder `X25519MLKEM768`, el saludo postcuántico):

   ```bash
   docker compose exec pqc-client-orchestrator sh -c 'printf "GET / HTTP/1.0\r\n\r\n" | openssl s_client -connect pqc-server:4434 -groups X25519MLKEM768 -ign_eof 2>&1 | grep -E "group|PQC-Bench"'
   ```

3. **Correr un experimento**, por ejemplo la red móvil mala con saludo híbrido. Se ven los controles de calidad y las 5 rondas de 100 conexiones:

   ```bash
   make exp EXP=EXP_06
   ```

4. **Abrir la página de resultados** `output/dashboard.html` (doble clic). Es la mejor forma de mostrarlo en una exposición:
   - Elige "Red móvil mala": el texto explica que el híbrido tarda solo un poco más y que no falla más.
   - Cambia a "5 % más lento (p95)": la página dice que esa diferencia **no es real**.
   - Pasa el cursor por "¿Cuántos ya se conectaron a los X ms?" para comparar las dos curvas.
   - Muestra "¿Se repite en cada campaña?" para enseñar que el resultado no fue suerte.

5. *(Opcional)* Las figuras para el artículo están en `output/figures/`:
   - `fig1`: tiempos por tipo de red.
   - `fig2`: efecto del tamaño del paquete.
   - `fig3`: conexiones fallidas.
   - `fig4`: las 3 campañas.
   - `statistical_tests.csv`: el veredicto de las pruebas estadísticas.

---

## 13. Preguntas que te pueden hacer (y cómo responderlas)

**¿Por qué no usaron celulares y servidores reales?**
Porque en una red real no puedes controlar el clima: cada prueba saldría distinta. Con el laboratorio podemos poner exactamente "50 ms de retraso y 1 % de pérdida" y repetirlo cuantas veces queramos. Así trabajan también los estudios que citamos.

**¿Por qué 100 usuarios a la vez?**
Para simular un servidor con carga real, no una sola persona. Así se ve si el cálculo extra del saludo nuevo afecta cuando muchos llegan a la vez.

**¿Por qué 3 segundos de límite?**
Porque pasado ese tiempo una persona ya percibe la página como "colgada". Se cuenta como fallo de conexión.

**¿Cómo saben que la diferencia no es casualidad?**
Por dos caminos. Las pruebas estadísticas dicen que la probabilidad de que sea azar es menor al 5 %. Y la misma tendencia aparece en las 3 campañas repetidas, turnando qué método se mide primero.

**¿Para qué sirve el escenario de control?**
Para comparar con justicia. La red con VPN tiene paquetes pequeños y 50 ms de retraso. El control tiene el mismo retraso pero paquetes normales. Si el híbrido empeora solo en la VPN, sabemos que la culpa es del tamaño del paquete y no del retraso.

**¿Los resultados confirman la hipótesis?**
La primera parte, en parte: en la red perfecta la diferencia existe y es real, aunque son milésimas de segundo. La segunda parte (que en redes malas el saludo nuevo empeora mucho o falla más) **no se cumplió**: la diferencia es pequeña y los fallos son iguales. Eso también es un resultado válido y útil, porque indica que migrar es viable.

**¿Qué es una campaña? ¿Es lo mismo que un escenario?**
No. Un escenario es un tipo de red (hay 5). Una campaña es pasar una vez por todos los experimentos de todos los escenarios. `make bench-full` hace 3 campañas seguidas para comprobar que el resultado se repite (sección 4).

**¿Por qué cambian un poco los números entre campañas?**
Porque es una laptop, no un servidor dedicado. Su procesador cambia de velocidad según la temperatura y si está con batería. Por eso repetimos 3 veces, alternamos el orden y anotamos las condiciones del equipo. La tendencia general se mantiene en todas las campañas.

**¿Se puede repetir en otro país?**
Sí. Basta con cambiar los valores de red en `scenarios_config.json`, por ejemplo con los datos del regulador de otro país, y volver a correr el comando.

**¿Se pueden ver los resultados en una pantalla, no solo en tablas?**
Sí. Además de los gráficos (PNG) y tablas (CSV) que pide el artículo, el laboratorio genera **una página interactiva** (`output/dashboard.html`). Se abre con doble clic, sin Internet, y muestra los dos métodos lado a lado:

- eliges el tipo de red y si quieres ver al usuario típico o al más lento;
- lees un veredicto en lenguaje sencillo;
- pasas el cursor por los gráficos para ver cada valor.

Es un complemento para explorar y exponer. Las figuras del artículo siguen siendo las PNG.
