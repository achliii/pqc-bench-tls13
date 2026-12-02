# PQC-Bench TLS 1.3

Banco de pruebas en contenedores que mide la penalización de latencia de *handshake*, la fragmentación TCP y la tasa de éxito de **TLS 1.3 híbrido postcuántico (X25519MLKEM768)** frente a **TLS 1.3 clásico (X25519)**, con **100 usuarios concurrentes** y bajo 4 escenarios de red degradada (8 experimentos, `EXP_01`–`EXP_08`).

Implementa la Sección 3 (Metodología) del artículo *"Evaluación empírica del rendimiento y resiliencia del intercambio de claves híbrido postcuántico en TLS 1.3 bajo condiciones de carga concurrente y red degradada"* y los contratos `01_network_scenarios_contract.md` y `02_telemetry_output_contract.md`.

## Arquitectura

```
docker compose (red bridge pqc_bench_net, 172.28.0.0/16)
├── pqc-server (172.28.0.10, CPU 0,1,4,5)   receta OQS: nginx 1.28 + OpenSSL 3.5.9 + liboqs 0.16 + oqs-provider 0.12
│   ├── :4433  TLS 1.3 solo X25519
│   └── :4434  TLS 1.3 solo X25519MLKEM768
└── pqc-client-orchestrator (172.28.0.20, CPU 2,3,6,7, NET_ADMIN)   Python 3.13 + OpenSSL 3.5.9
    ├── bench/network_shaper.py    tc netem + MTU sobre eth0  -> output/network_state.json
    ├── bench/load_runner.py       100 hilos x 5 iteraciones  -> output/raw/, output/manifests/
    ├── bench/run_experiments.py   orquesta EXP_01..EXP_08 (+ control y réplicas)
    ├── bench/stats_tests.py       Mann-Whitney, IC bootstrap de ΔL, Fisher, Holm
    ├── bench/analytics_plotter.py figuras 300 dpi + tablas  -> output/figures/
    └── bench/dashboard.py         página interactiva        -> output/dashboard.html
```

| Archivo | Qué contiene |
|---|---|
| `config/scenarios_config.json` | Matriz oficial de los 8 experimentos, el escenario de control opcional (`SCN_05`, `EXP_09`/`EXP_10`) y los parámetros de red de cada escenario |
| `bench/config.py` | Parámetros globales (100 usuarios, 5 iteraciones, warm-up 10, timeout 3000 ms) y validación de la matriz |
| `server/` | Imagen del servidor compilada desde código fuente (receta oficial de Open Quantum Safe con OpenSSL 3.5): `nginx.conf` (un grupo por puerto, sin reanudación), `openssl-bench.cnf`, certificado ECDSA P-256 |
| `client/` | Imagen del cliente/orquestador (iproute2, ethtool, openssl, pandas, matplotlib) |
| `bench/mock_telemetry.py` | Datos simulados para desarrollar el graficador sin Docker |
| `tests/` | Pruebas unitarias (pytest) |

## Requisitos

- Docker y Docker Compose v2 (Linux, o Docker Desktop con WSL2 en Windows).
- Conexión a Internet la primera vez: la imagen del servidor descarga y compila OpenSSL, liboqs, oqs-provider y nginx (unos 10–15 minutos; después queda en caché).
- Para correr las pruebas y los datos simulados en el host: Python ≥ 3.11 con `pytest`, `pandas`, `matplotlib`, `numpy` (o usar `make test-docker`). SciPy es opcional: solo se usa en las pruebas para validar `stats_tests.py`.
- **CPU:** por defecto el servidor usa las CPU lógicas `0,1,4,5` y el cliente `2,3,6,7`, es decir, dos núcleos físicos completos cada uno en un procesador de 4 núcleos y 8 hilos. En otro equipo revisa qué CPU son hermanas con `cat /sys/devices/system/cpu/cpu0/topology/thread_siblings_list` y ajusta los valores antes de `make up`, por ejemplo `PQC_SERVER_CPUSET=0,2 PQC_CLIENT_CPUSET=1,3 make up`.
- **Energía (para la campaña final):** conecta el cargador y elige el perfil de energía "Rendimiento". Con batería o en modo ahorro la CPU cambia de frecuencia y la latencia varía mucho, sobre todo en la red ideal. El orquestador avisa si detecta esa situación, y cada manifiesto registra `on_ac_power`, `cpu_governor` y `cpu_energy_preference`.

## Cómo ejecutarlo

### 1. Levantar el entorno

```bash
make up
```

(equivale a `docker compose up -d --build`). Comprobación rápida de ambos puertos:

```bash
docker compose exec pqc-client-orchestrator sh -c 'printf "GET / HTTP/1.0\r\n\r\n" | openssl s_client -connect pqc-server:4434 -groups X25519MLKEM768 -ign_eof 2>&1 | grep -E "group|PQC-Bench"'
```

Debe mostrar `Negotiated TLS1.3 group: X25519MLKEM768`.

### 2. Campaña completa (8 experimentos + figuras)

```bash
make bench
```

Tarda ~2 minutos. Al terminar, la red del contenedor queda restaurada (sin netem, MTU 1500) y los archivos de `output/` pertenecen a tu usuario.

### 2b. Campaña para el artículo (3 réplicas + control + estadística)

```bash
make bench-full
```

Equivale a `run_experiments.py --replicas 3 --with-control --plot` y tarda unos 6 minutos:

- Repite la campaña completa 3 veces. La primera queda en `output/` y las demás en `output/replicas/R02`, `R03`.
- Alterna el orden Clásico/Híbrido entre réplicas (contrabalanceo), para que la deriva del equipo no favorezca siempre al mismo método.
- Añade el escenario de control `SCN_05` (50 ms, 0 %, MTU 1500), que permite aislar el efecto del MTU comparándolo con el Escenario 4.
- Genera las pruebas de significancia y la tabla de estabilidad entre campañas.

Las opciones también se pueden usar por separado, por ejemplo `--replicas 5` o solo `--with-control`.

### 3. Un experimento suelto (flujo del contrato 01, paso a paso)

```bash
docker compose exec pqc-client-orchestrator python bench/network_shaper.py --exp EXP_04
```

```bash
docker compose exec pqc-client-orchestrator python bench/load_runner.py --exp EXP_04
```

`network_shaper.py --dry-run` imprime los comandos `tc`/`ip` sin ejecutarlos; `--reset` restaura la red. También existe `make exp EXP=EXP_04`.

### 4. Regenerar figuras y tabla

```bash
make plots
```

### 5. Página interactiva de resultados

```bash
make dashboard
```

Genera `output/dashboard.html`. Se abre con doble clic en cualquier navegador y funciona **sin Internet ni servidor**, porque los datos van dentro del archivo. `make bench` y `make bench-full` la generan automáticamente al final.

Qué permite hacer:

- **Elegir el tipo de red** (incluido el control) y **qué usuario mirar**: el típico (p50) o el 5 % más lento (p95).
- **Leer un veredicto en lenguaje sencillo**: cuánto más lento es el híbrido, si la diferencia es real según la estadística, si se repitió en todas las campañas y si hubo más fallos. Va acompañado de tarjetas con los números clave y el peso del saludo.
- **Explorar cuatro gráficos interactivos** (pasa el cursor para leer valores; clic para seleccionar):
  - el tiempo en cada tipo de red;
  - qué porcentaje ya se conectó a los X ms;
  - la mediana ronda por ronda;
  - la diferencia en cada campaña repetida.
- **Consultar la tabla completa** con rangos probables y fallos.

También tiene modo claro y oscuro, se adapta al celular y muestra avisos si los datos son simulados o si se midió con batería. Las figuras PNG siguen siendo las del artículo; la página es para explorar y exponer.

### 6. Pruebas sin Docker (datos simulados)

```bash
make mock
```

Escribe en `output_mock/` y genera las figuras con la marca de agua **DATOS SIMULADOS** y la página `output_mock/dashboard.html`, también avisando que los datos son simulados (los números del mock vienen del contrato 02 y **no** deben usarse en el artículo).

```bash
make test
```

## Salidas

| Ruta | Contenido |
|---|---|
| `output/network_state.json` | Estado verificado del kernel (`shaper_status`: `READY`, `INVALID_ENV` o `RESET`) |
| `output/raw/EXP_XX_raw.csv` | 500 filas por experimento (5 iteraciones × 100 hilos) |
| `output/manifests/EXP_XX_manifest.json` | Estadísticos (media, desviación, p50, p95, p99), tasa de fallos, volumen del handshake, validación previa, versiones |
| `output/logs/EXP_XX_invalid_env.json` | Motivo del aborto cuando la corrida es `INVALID_ENV` |
| `output/figures/fig1_latency_comparison_bar.png` | p50/p95 clásico vs. híbrido por escenario, con ΔL(p50) |
| `output/figures/fig2_mtu_fragmentation_impact.png` | (a) segmentos TCP por handshake con MTU 1500 vs 1280; (b) p50 con MTU 1500 (control) vs 1280. Sin control, la distribución del Escenario 4 |
| `output/figures/fig3_failure_rate_hostile.png` | Tasa de fallos (TIMEOUT / TCP_RESET) por escenario |
| `output/figures/fig4_campaign_stability.png` | ΔL(p50) de cada campaña y su media, por escenario (solo con réplicas) |
| `output/figures/summary_table_ieee.csv` | Tabla para el artículo: p50, p95, ΔL, R_éxito, bytes, segmentos y variación entre iteraciones (CV) |
| `output/figures/statistical_tests.csv` | Significancia por escenario: Mann-Whitney (p ajustado por Holm), tamaño del efecto, IC 95 % de ΔL p50/p95, prueba exacta de Fisher sobre fallos |
| `output/figures/campaign_stability.csv` | ΔL(p50) de cada campaña, media, desviación, mínimo, máximo y cuántas campañas muestran al híbrido más lento |
| `output/dashboard.html` | Página interactiva autocontenida para explorar los resultados (ver "Página interactiva de resultados") |
| `output/campaign.json`, `output/replicas/RNN/` | Identificador de la campaña (`campaign_group`), orden de ejecución, estado de energía y las réplicas |

El CSV crudo conserva las 8 columnas del contrato en el mismo orden y añade al final `tcp_connect_ms`, `tls_bytes_sent`, `tls_bytes_received`, `tcp_retransmissions` y `error_detail`, que alimentan la métrica de volumen del handshake (Sección 3.4).

## Resultados explicados de forma sencilla

> Datos del 02/12/2026, servidor y cliente con OpenSSL 3.5.9 y CPU separadas, en una laptop Intel i7-8565U (4 núcleos / 8 hilos, 7.6 GB de RAM). La campaña completa se repitió **3 veces** alternando el orden de los métodos. La tabla muestra la primera campaña (`output/`); la columna "En las 3 campañas" muestra el rango de las tres.
>
> ⚠️ Se midió **con batería y en modo de ahorro de energía**. Por eso la red ideal varía bastante. Para la campaña definitiva del artículo conviene repetir `make bench-full` con el cargador conectado y el perfil "Rendimiento".

**La idea en una frase:** el cifrado postcuántico (híbrido) protege contra futuras computadoras cuánticas a cambio de mandar unas 3 veces más datos al conectarse. Eso lo hace algo más lento, sobre todo cuando la red es buena. Pero la diferencia es de milésimas de segundo y casi no cambia cuántas conexiones fallan.

Cada vez que abres una página segura (con candado), tu dispositivo y el servidor primero se saludan y acuerdan una clave secreta. Ese saludo se llama *handshake*. Medimos cuánto tarda con el método actual (**clásico**) y con el nuevo (**híbrido**), con 100 personas conectándose al mismo tiempo y en cinco tipos de red.

| Tipo de red | Clásico | Híbrido | ¿Cuánto más lento es el híbrido? | En las 3 campañas | ¿La diferencia es real?* | Conexiones fallidas (de 500) |
|---|---|---|---|---|---|---|
| Red perfecta (como un cable en casa) | 59 ms | 90 ms | 54 % (32 ms) | entre +20 % y +54 % | Sí (efecto mediano) | Ninguna |
| 4G normal en Perú | 85 ms | 97 ms | 13 % (11 ms) | entre +4 % y +14 % | Sí (efecto pequeño) | Ninguna |
| Red móvil mala (mucho retraso, se pierden paquetes) | 179 ms | 192 ms | 7 % (13 ms) | entre +1 % y +7 % | Sí (efecto pequeño) | 3 clásico, 1 híbrido: **sin diferencia real** |
| Red con VPN (paquetes más pequeños, 1280 B) | 91 ms | 98 ms | 7 % (7 ms) | entre +7 % y +10 % | Sí (efecto pequeño) | Ninguna |
| Control: igual que la VPN pero con paquetes normales (1500 B) | 91 ms | 89 ms | −2 % (casi igual) | entre −2 % y +8 % | No | Ninguna |

*ms = milisegundos (milésimas de segundo). Los tiempos son los del usuario típico (la mediana, p50).*
*\* "¿La diferencia es real?" resume las pruebas estadísticas (`statistical_tests.csv`): "Sí" significa que es muy poco probable que la diferencia se deba al azar (p < 0.05). El "efecto" dice qué tan grande es: despreciable, pequeño, mediano o grande.*

**Qué significa cada fila:**

- **Red perfecta.** Es donde el híbrido sale más lento, porque aquí no hay red que esperar y solo se nota el trabajo extra del procesador. Pasó en las 3 campañas (entre 20 % y 54 %), aunque es la fila que más varía: con batería, el procesador cambia de velocidad y lo que más se ve afectado es justamente el cálculo. En tiempo real son unas 20 a 30 milésimas de segundo, algo que una persona no percibe.
- **4G normal.** Con el retraso normal de la red, el cálculo extra pesa menos. El híbrido sale entre 4 % y 14 % más lento, unas 10 milésimas de segundo.
- **Red móvil mala.** Esperábamos que aquí el híbrido sufriera mucho más, porque manda más datos y hay más que perder. **No pasó.** En el usuario típico tarda solo entre 1 % y 7 % más. En el 5 % más lento (p95) ambos esperan unos 0.67 segundos, y esa diferencia no es estadísticamente real. Los fallos fueron mínimos y parejos (3 contra 1, sin diferencia real). Lo que retrasa la conexión es la mala red, no el tipo de cifrado.
- **Red con VPN y su control.** Esta comparación es nueva y responde a la pregunta del MTU. Con paquetes normales (control) el híbrido tarda casi lo mismo que el clásico: un 3 % más en promedio, sin diferencia real. Con paquetes de VPN el saludo híbrido se parte en más pedazos (11 en lugar de 9) y la desventaja sube a un 8 % (unas 7 milésimas de segundo). Es decir, **achicar el paquete sí perjudica un poco más al híbrido, pero el efecto es pequeño**.

**¿Por qué el híbrido es más "pesado"?** El saludo clásico intercambia unos **1 090 bytes** y el híbrido unos **3 350 bytes**, unas 3 veces más. Es como mandar una carta de 3 hojas en lugar de 1. En una red buena casi no se nota, pero ocupa más espacio.

**¿Qué pasa con la hipótesis del artículo?**

| Parte de la hipótesis | ¿Se cumple? |
|---|---|
| En red ideal, el híbrido agrega una sobrecarga **marginal** en p50 | **En parte.** La diferencia existe y es estadísticamente real (efecto mediano, +20 % a +54 %), pero en tiempo absoluto son unas 20 a 30 milésimas de segundo |
| En red móvil hostil, el híbrido empeora **significativamente** el p95 | **No.** p95: +2 %, con un intervalo de confianza de −1 % a +8 %, que incluye el cero |
| En red móvil hostil, el híbrido **falla más** por timeout | **No.** 3 fallos (clásico) frente a 1 (híbrido), prueba de Fisher p = 1.0 |
| Con MTU 1280, la fragmentación empeora significativamente el p95 | **Débilmente.** p95: +6 %, con intervalo de +0.2 % a +10 %. Es real pero pequeño, y frente al control solo añade unos 5 puntos porcentuales |

Que la segunda parte no se cumpla también es un resultado válido y útil: indica que migrar al cifrado híbrido es viable incluso en redes móviles degradadas.

**Conclusión práctica:** adoptar hoy el cifrado híbrido postcuántico cuesta poco en velocidad (milésimas de segundo) y no aumenta los fallos de conexión, incluso en redes móviles peruanas. El retraso y las pérdidas de la red pesan bastante más que el cambio de cifrado.

Las figuras de `output/figures/` muestran estos números en gráficos:

- `fig1`: compara los tiempos.
- `fig2`: muestra los pedazos y el efecto del MTU frente al control.
- `fig3`: muestra las conexiones fallidas.
- `fig4`: muestra cuánto cambia la diferencia entre las 3 campañas.

Para explorarlos de forma interactiva, abre `output/dashboard.html`.

## Decisiones de implementación

- **Medición.** `handshake_time_ms` mide solo la negociación TLS (del ClientHello al Finished del servidor), con `perf_counter_ns`. El saludo TCP va aparte en `tcp_connect_ms`. El timeout de 3000 ms cubre ambos, así que un SYN perdido también cuenta. Los 100 hilos arrancan a la vez con una barrera. Los segmentos y bytes salen de `TCP_INFO` del kernel en cada conexión, no de estimaciones.
- **Latencia y pérdida.** El retardo se aplica solo a la salida del cliente, así que el RTT añadido es igual a `delay_ms`; OSIPTEL también reporta la latencia como ida y vuelta. La pérdida se aplica **en ambos sentidos** (`ifb0` para la bajada), porque los segmentos del servidor también deben poder perderse. Esto se configura con `loss_direction` (`"both"` o `"egress"`) en `scenarios_config.json`. TSO, GSO y GRO se desactivan para que netem descarte segmentos individuales.
- **Un grupo por proceso.** OpenSSL 3.5 envía por defecto key shares de X25519MLKEM768 **y** X25519, lo que inflaría el ClientHello clásico (1536 B en lugar de 302 B). El módulo `ssl` de Python 3.13 no permite elegir el grupo, así que `load_runner.py` se relanza con un `OPENSSL_CONF` que fija `Groups = X25519` o `Groups = X25519MLKEM768`.
- **Validación temprana (fail-fast).** Antes de lanzar los hilos, `load_runner.py` verifica:
  1. que `network_state.json` esté en `READY` y corresponda al escenario;
  2. que el puerto responda;
  3. que haya un handshake de prueba correcto;
  4. que un handshake contra el puerto del **otro** protocolo falle, lo que prueba que el cliente ofrece un solo grupo;
  5. con `openssl s_client`, cuál es el grupo negociado y que el servidor no envíe Session Tickets.

  Si algo falla, la corrida termina como `INVALID_ENV` con código de salida 2, sin escribir CSV ni manifiesto, y la campaña se detiene.
- **Sin reanudación.** Se usa `ssl_session_tickets off` y `ssl_session_cache off`. Además, `NumTickets = 0` en `server/openssl-bench.cnf`, porque nginx seguía enviando NewSessionTicket en TLS 1.3 aunque los tickets estuvieran en `off`. Del lado del cliente se usa `OP_NO_TICKET`.
- **Servidor con OpenSSL 3.5.** La imagen publicada `openquantumsafe/nginx` trae OpenSSL 3.4. Por eso `server/Dockerfile` reproduce la receta oficial de Open Quantum Safe (`oqs-demos/nginx`) compilando nginx 1.28.0 con **OpenSSL 3.5.9**, **liboqs 0.16.0** y **oqs-provider 0.12.0**. Así servidor y cliente usan la misma versión de OpenSSL.
  - Ambos proveedores (`default` y `oqsprovider`) están activos. Con `config_diagnostics = 1`, si oqs-provider no carga, el servidor no arranca.
  - oqs-provider 0.12 ya no incluye su propia versión de X25519MLKEM768 cuando corre sobre OpenSSL 3.5, así que el grupo híbrido evaluado lo implementa OpenSSL de forma nativa (FIPS 203). Se comprueba con `openssl list -kem-algorithms`, que muestra `X25519MLKEM768 @ default`. oqs-provider aporta los demás algoritmos de liboqs.
- **Autenticación constante.** El servidor usa un certificado ECDSA P-256 propio en ambos puertos. La receta OQS genera por defecto un certificado ML-DSA (~7.5 KB) que habría dominado el volumen del handshake.
- **Aislamiento de CPU.** Servidor y cliente corren en núcleos físicos distintos (`cpuset` en `docker-compose.yml`), así que el generador de carga no le quita CPU al servidor. nginx detecta los 4 hilos que tiene asignados y arranca 4 *workers*. Cada manifiesto guarda el modelo de CPU, los núcleos de cada contenedor, la RAM, el kernel, la carga del equipo al inicio y al final, y el estado de energía.
- **Pruebas estadísticas (`bench/stats_tests.py`).** Para cada escenario se compara Híbrido frente a Clásico con:
  - **Mann-Whitney U** sobre las latencias `HANDSHAKE_OK`, porque no asume normalidad;
  - el **tamaño del efecto** (correlación biserial por rangos, r_rb);
  - **intervalos de confianza bootstrap del 95 %** para ΔL de p50 y p95 (5 000 remuestreos, semilla fija);
  - la **prueba exacta de Fisher** sobre las conexiones fallidas.

  Los p-valores se ajustan con **Holm-Bonferroni** sobre los escenarios evaluados. Las funciones no dependen de SciPy, pero las pruebas unitarias las comparan con SciPy.
- **Límite de la prueba por conexión.** Las 100 conexiones de una ronda comparten servidor, así que no son del todo independientes. Con 500 muestras, Mann-Whitney detecta diferencias de pocos milisegundos que pueden deberse al estado del equipo y no al protocolo. Por eso la conclusión se apoya también en las **réplicas**: un efecto es sólido si aparece con el mismo signo en todas las campañas (`campaign_stability.csv`).
- **Versiones fijadas** (imágenes base por digest y etiquetas exactas de OpenSSL, liboqs, oqs-provider y nginx) para que la campaña sea reproducible.
