# JARVIS · Probabilidad, percepción y conexiones locales

**Primera entrega experimental, 20 de diciembre de 2026.** Base modular `a23509e`.
El núcleo matemático funciona con la biblioteca estándar de Python. El reconocimiento emplea CPU y modelos locales por demanda. Ningún comando del laboratorio llama a un modelo generativo.

Para utilizar el laboratorio desde la barra con voz y acceso al catálogo, sigue [la guía del panel](../../JARVIS.md). La preparación siguiente es la alternativa para usar solo el laboratorio.

## Primera ejecución en Arch Linux

Desde la raíz de una copia de esta rama, como usuario normal, ejecuta lo siguiente.

```bash
bash scripts/preparar_lab.sh
source .venv-lab/bin/activate
jarvis --lab eventos 110101
jarvis --lab tendencia 60 24 31 39 46 53 --dt 1 --varianza 1 --q 0.02
```

El script crea un entorno virtual independiente, instala el extra `sensores`, descarga unos 69 MB de pesos con verificación SHA-256, muestra el diagnóstico y ejecuta los experimentos sintéticos. El primer arranque requiere Internet. El diagnóstico enumera entradas sin grabar. Si ya tienes otro entorno, puedes usar `python -m pip install -e '.[sensores]'` y después `jarvis --lab modelos`.

En la terminal interactiva de JARVIS escribe `/lab eventos 110101` o `/lab` para ver la ayuda. Los comandos se procesan localmente, fuera del historial y del conjunto de herramientas del modelo. Para usar solo matemáticas basta instalar el proyecto base con `python -m pip install -e .`.

### Comprobación de dispositivos

1. Ejecuta `jarvis --lab estado`. Busca una cámara V4L2, al menos una entrada de audio y tres modelos verificados. Un dispositivo listado puede estar ocupado.
2. Si falta audio, verifica el paquete `portaudio` de Arch y la entrada elegida en PipeWire. Si falta cámara, comprueba el interruptor físico, los permisos de la sesión y qué aplicación usa la cámara. Algunos nodos de vídeo solo exponen metadatos.
3. Para Wi-Fi se usa `nmcli` de NetworkManager. Para Bluetooth se usa `bluetoothctl` de bluez-utils con el servicio BlueZ. La configuración inicial de las radios corresponde al sistema. Si ya utilizas otro gestor de red, evita activar dos gestores simultáneamente.
4. Elige índices explícitos cuando haya varias entradas. Prueba primero cada modalidad, luego ambas. El contexto de entrada debe estar libre de otras voces y rostros.

### Registro y reconocimiento

```bash
jarvis --lab registrar Joseph
jarvis --lab reconocer
jarvis --lab reconocer --modo cara --camara 0
jarvis --lab reconocer --modo voz --microfono 2
jarvis --lab perfiles
```

Sustituye 2 por el índice real. El registro requiere consentimiento, confirmación local y una frase privada de al menos doce caracteres. La primera vez se pide dos veces. Usa una frase larga exclusiva. Haz tres tomas del rostro con ligeros cambios de ángulo y tres de voz de cuatro segundos con frases distintas. Si una falla, se descarta el registro parcial. También puedes registrar solo una modalidad con `--modo cara` o `--modo voz`. Un alias existente no se sobrescribe. Para reemplazarlo, usa `jarvis --lab borrar Joseph` y vuelve a registrarlo. No existe recuperación de la frase.

El registro guarda el alias y los vectores medios cifrados en `paths.data_dir/laboratorio/perfiles.enc`. Por defecto está en `~/.local/share/jarvis/laboratorio/`. El directorio privado usa 0700 y los archivos 0600. La clave se deriva con scrypt y sal aleatoria. Fernet autentica el contenido. La ruta está protegida frente a las herramientas del asistente en la configuración normal. No cambies el directorio de datos a una carpeta pública o sincronizada. Los procesos con acceso a tu cuenta siguen siendo un riesgo. El borrado lógico no alcanza copias de seguridad previas. El comando `/olvida` solo cubre memoria conversacional.

**Límites.** La imagen y el audio se adquieren en instantes separados, en memoria, con un proceso de corta duración por toma. El laboratorio no crea grabaciones. Los alias y resultados se ven en la terminal. Un desacuerdo no demuestra quién está hablando frente a la cámara. No se distinguen voces superpuestas, no se comprueba presencia física frente a fotos o grabaciones y no se transcribe. Una coincidencia jamás cambia permisos. Registra solamente personas que acepten participar. No uses esta función para abrir puertas, autorizar pagos, evaluar estudiantes o conceder acceso.

### Wi-Fi y Bluetooth

```bash
jarvis --lab wifi
jarvis --lab bt
```

Los listados muestran perfiles Wi-Fi guardados y dispositivos Bluetooth emparejados. Usa el identificador sin comillas impresas en `jarvis --lab wifi UUID` o `jarvis --lab bt MAC`. La conexión exige confirmación local y una segunda consulta de estado. Cambiar de red puede interrumpir la sesión. El primer emparejamiento y la gestión de claves se hacen en el escritorio. No se inicia servidor, no se transfieren imágenes y no se abre un canal de control remoto. Para leer un sensor BLE o enviar órdenes a un ESP32 aún hará falta su protocolo de datos. En auriculares Bluetooth comprueba que el perfil seleccionado expone micrófono y admite 16 kHz o más.

## Investigación matemática y resultados

**Pregunta.** ¿Cuánta información hace falta mantener para obtener una previsión útil sin guardar vídeo ni mantener la GPU activa? Se implementaron dos modelos de eventos y otro de mediciones continuas. El usuario suministra la secuencia en orden. Las estimaciones no se actualizan en segundo plano.

### 1. Eventos binarios

En ventanas comparables, 1 significa que ocurrió el evento y 0 que se observó su ausencia. Una ventana sin observación no es un cero. Si omites intervalos, separa las secuencias antes de estudiar transiciones. Con prior Beta(1,1), tras observar éxitos y fallos basta mantener los dos recuentos.

$$
a=1+\sum y_i,\quad b=1+n-\sum y_i,\qquad
P(Y_{n+1}=1)=\frac a{a+b},\qquad
\sigma_p=\sqrt{\frac{ab}{(a+b)^2(a+b+1)}}.
$$

La desviación describe la incertidumbre sobre la tasa subyacente. Para Markov de orden uno se mantienen dos pares de recuentos, según el estado anterior. Sin transición previa se pronostica 0,5. El coste por actualización es constante. El modelo global supone estabilidad de la tasa y Markov supone estabilidad de las probabilidades de transición.

**Evaluación.** Se predice antes de leer cada resultado y después se actualiza. Todas las alternativas empiezan en 0,5. La pérdida de Brier binaria es la media de los errores de probabilidad al cuadrado. Un valor inferior es mejor.

| Serie sintética | Beta global | Markov | Repetir último | Siempre 0,5 |
|---|---:|---:|---:|---:|
| 300 eventos independientes, tasa 0,8 | 0,14672 | 0,14965 | 0,28083 | 0,25000 |
| 150 ceros y luego 150 unos | 0,25171 | 0,00838 | 0,00417 | 0,25000 |

Con el cambio abrupto, la tasa global final queda en 0,5 y Markov estima 0,9934 para el próximo paso. Repetir el último estado da el menor error en esa serie. Antes de seleccionar un algoritmo para casa, hay que medir con suficiente historial posterior al ajuste y distintos patrones de cambio. Las simulaciones no demuestran rendimiento doméstico.

### 2. Mediciones continuas

El filtro de Kalman modela nivel y pendiente. Para intervalo $h$, intensidad de ruido de proceso $q$ y ruido de medida con varianza $R$ se usan las matrices siguientes.

$$
F=\begin{pmatrix}1&h\\0&1\end{pmatrix},\quad
Q=q\begin{pmatrix}h^3/3&h^2/2\\h^2/2&h\end{pmatrix},\quad H=(1,0).
$$

El estado inicial usa la primera medida, pendiente cero y covarianza diagonal $(R,1)$. Cada paso propaga la covarianza con $FPF^T+Q$ y corrige con la innovación. La salida `p_al_menos` es la probabilidad gaussiana de que el nivel latente alcance o supere el umbral en la próxima muestra. No calcula la probabilidad de haberlo cruzado en cualquier instante. Si el nivel está en °C y el tiempo en minutos, R se expresa en °C² y q en °C²/min³.

| 100 observaciones sintéticas | RMSE Kalman | RMSE repetir último |
|---|---:|---:|
| Rampa con ruido | 1,263 | 1,524 |
| Valores alternos 20 y 25 | 3,330 | 5,000 |

Para la segunda serie, repetir el valor de hace dos pasos sería exacto a partir de la tercera muestra. Hay que comparar también con predictores periódicos. Los valores por defecto son ilustrativos. No se ha calibrado una sonda ni implementado un mecanismo de protección térmica.

### 3. Identificación como decisión con rechazo

YuNet detecta un único rostro y SFace produce 128 componentes tras alinear la imagen. CAM++ en sherpa-onnx produce 512 componentes de voz. Se normaliza cada vector, se exige coherencia entre muestras y se normaliza de nuevo la media. Se compara mediante producto escalar de vectores unitarios. La puntuación es un coseno, sin interpretación porcentual.

| Modalidad | Mínimo experimental | Separación mínima del segundo candidato |
|---|---:|---:|
| Cara | 0,50 | 0,08 |
| Voz | 0,55 | 0,10 |

Por debajo del mínimo se devuelve desconocido. Dos candidatos demasiado cercanos dan resultado ambiguo. Un solo perfil no permite contrastar el margen. No se multiplican puntuaciones de cara y voz porque faltan probabilidades calibradas y garantías de independencia.

**Prueba técnica en CPU.** Con tres audios de referencia de un hablante, las dos tomas reservadas del mismo hablante coincidieron (0,860 y 0,698). Las nueve de otros dos hablantes quedaron por debajo del umbral (máximo 0,341). Son solo tres personas y las comparaciones comparten sujetos. En visión, la misma imagen al reducir el brillo obtuvo 0,987 y otra imagen ampliada 0,111. La segunda en resolución original se rechazó por tamaño. Ampliar una imagen no añade detalle. Estas verificaciones comprueban la ejecución, sin validar tasas de error en español o con la cámara de la laptop.

**Protocolo de validación doméstica.** Separar días de registro, ajuste y prueba. Incluir iluminación, gafas, distancia y ruido distintos. Medir por separado rechazo de registrados, aceptación de desconocidos, confusiones y fallos de captura. Reservar identidades desconocidas para la evaluación. Elegir umbral y margen antes de abrir el conjunto final. `jarvis --lab tasa 0 9` da un límite superior de Wilson al 95 % de aproximadamente 0,299 para nueve ensayos independientes. Con tomas correlacionadas de dos personas esa interpretación no es válida. Recabar más sesiones y evaluar por persona.

## Reproducibilidad y fuentes

```bash
python -m pip install -e '.[dev,sensores]'
bash scripts/check.sh
python scripts/evaluar_lab.py
python scripts/evaluar_lab.py --muestras /ruta/muestras --modelos ~/.local/share/jarvis/laboratorio
```

La semilla es 347. La última prueba es opcional y local. Usa las muestras de [OpenCV](https://github.com/opencv/opencv/tree/master/samples/data) lena.jpg y messi5.jpg con nombres test.jpg y other.jpg, y los 14 WAV de la [distribución de sherpa](https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-recongition-models) con nombres originales. No se incluyen datos biométricos, audios ni pesos en Git. El programa no descarga muestras. La prueba automatizada usa dobles para cámara, audio y radios. Se comprobó la carga e inferencia real de los tres modelos en Linux x86-64 con Python 3.12 y 3.14. No se ha comprobado la instalación física en Arch.

- [Stanford CS109, actualización Beta–Bernoulli](https://web.stanford.edu/class/archive/cs/cs109/cs109.1216/lectures/21_beta.pdf) y [pérdida de Brier](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.brier_score_loss.html).
- [Hyndman y Athanasopoulos, evaluación temporal](https://otexts.com/fpp3/tscv.html) y [Särkkä, Bayesian Filtering and Smoothing](https://users.aalto.fi/~ssarkka/pub/cup_book_online_20131111.pdf).
- [NIST, intervalos de Wilson](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm).
- [OpenCV, alineación y vectores faciales](https://docs.opencv.org/4.8.0/da/d09/classcv_1_1FaceRecognizerSF.html), [CAM++](https://arxiv.org/abs/2303.00332) y [sherpa-onnx, identificación del hablante](https://k2-fsa.github.io/sherpa/onnx/speaker-identification/).
- [NIST SP 800-63B, límites de la biometría en autenticación](https://pages.nist.gov/800-63-4/sp800-63b.html) y [Fernet](https://cryptography.io/en/43.0.0/fernet/).
- [NetworkManager, nmcli](https://www.networkmanager.dev/docs/api/latest/nmcli.html) y [BlueZ, bluetoothctl](https://man.archlinux.org/man/bluetoothctl.1.en).
