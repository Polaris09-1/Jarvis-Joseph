import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

// Píldora de Jarvis para la barra (extra privado de "hola"): la barra carga cada .qml de
// ~/.local/share/hola/extras, y PildoraJarvis.qml ahí es un enlace a este archivo. Sin el enlace, no hay píldora.
// Interfaz integrada: una red de nodos y conexiones con colores de matugen y cinco estados visuales.
//   Cambiar el estado:  qs -c hola ipc call jarvis estado <reposo|escuchando|pensando|respondiendo|error>
//                       (o integracion/bin/jarvis-estado <estado>, o escribir el nombre en
//                        $XDG_RUNTIME_DIR/jarvis/estado)
//   Clic: alterna una superficie de la barra, sin crear una terminal.
// Consumo: dibuja solo lo que cambia, a 4 fotogramas por segundo en reposo y error y ~15 en los demás;
// tras 30 s en reposo se queda quieta del todo (0 fotogramas) hasta el siguiente cambio.
// Tras editar este archivo, reinicia la barra: hola no vigila esta carpeta.
Rectangle {
    id: j

    // Lo dan la barra (si no, valores por defecto para no fallar antes de recibirlos)
    property var tema: ({ primary: "#9ecaff", primaryText: "#003258", surface: "#101418", surfaceText: "#e0e2e8" })
    property var s: null
    property bool principal: false

    readonly property var estados: ["reposo", "escuchando", "pensando", "respondiendo", "error"]
    readonly property var nombres: ({ reposo: "en reposo", escuchando: "escuchando", pensando: "pensando",
                                      respondiendo: "respondiendo", error: "error" })
    property string estado: "reposo"
    readonly property string carpetaEstado: Quickshell.env("XDG_RUNTIME_DIR") + "/jarvis"
    // Enlace estable que crea integracion/instalar.sh hacia la carpeta integracion/ del repositorio:
    // así la píldora no depende de dónde esté clonado.
    readonly property string bin: Quickshell.env("HOME") + "/.config/jarvis/integracion/bin"

    function poner(e) {
        e = String(e || "").trim()
        if (j.estados.indexOf(e) < 0) return false
        j.estado = e
        if (j.principal) archivoEstado.setText(e + "\n")    // las demás barras lo leen del archivo
        return true
    }
    onEstadoChanged: { j.inicioReposo = Date.now(); reloj.restart() }

    // ===== Estado compartido (sobrevive a recargas de la barra) =====
    Process {
        running: true
        command: ["mkdir", "-p", "-m", "700", j.carpetaEstado]
        onExited: archivoEstado.path = j.carpetaEstado + "/estado"
    }
    FileView {
        id: archivoEstado
        printErrors: false
        watchChanges: true
        onFileChanged: reload()
        onLoaded: {
            var e = text().trim()
            if (j.estados.indexOf(e) >= 0 && e !== j.estado) j.estado = e
        }
    }

    IpcHandler {
        target: "jarvis"
        enabled: j.principal
        function estado(e: string): string { return j.poner(e) ? j.estado : "estados: " + j.estados.join(", ") }
        function info(): string { return j.estado }
        function abrir(): void { j.mostrar() }
        function alternar(): void { panel.visible ? j.ocultar() : j.mostrar() }
        function ocultar(): void { j.ocultar() }
    }

    function mostrar() {
        panel.visible = true
        if (vista.item && !backend.running) backend.running = true
        if (vista.item) vista.item.focusInput()
    }
    function ocultar() {
        if (vista.item && vista.item.challenge) vista.item.reply(true)
        panel.visible = false
    }
    property bool reiniciar: false
    Process {
        id: backend
        command: [j.bin + "/jarvis-lanzar", "--panel"]
        stdinEnabled: true
        stdout: SplitParser {
            onRead: data => {
                if (!vista.item) return
                vista.item.receive(data)
                if (!panel.visible && vista.item.challenge) vista.item.reply(true)
            }
        }
        onExited: {
            if (vista.item) vista.item.reset()
            if (j.reiniciar) {
                j.reiniciar = false
                Qt.callLater(() => { backend.running = true })
            } else if (panel.visible && vista.item) {
                vista.item.append("Aviso","El asistente se detuvo. Revisa el entorno local.")
            }
        }
    }
    PanelWindow {
        id: panel
        visible: false
        screen: j.QsWindow.window ? j.QsWindow.window.screen : null
        anchors { top: true; right: true }
        margins { top: 52; right: 14 }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        implicitWidth: Math.min(448, screen ? screen.width - 28 : 448)
        implicitHeight: Math.min(556, screen ? screen.height - 76 : 556)
        color: "transparent"
        Loader {
            id: vista
            anchors.fill: parent
            source: "file://" + Quickshell.env("HOME") + "/.config/jarvis/integracion/quickshell/PanelJarvis.qml"
            onLoaded: {
                item.accent = Qt.binding(() => j.tema.primary)
                item.ink = Qt.binding(() => j.tema.surfaceText)
                item.surface = Qt.binding(() => j.tema.surface)
                item.dispatch.connect(data => backend.write(data))
                if (panel.visible && !backend.running) backend.running = true
                item.dismiss.connect(() => j.ocultar())
                item.stateChangedByBackend.connect(e => j.poner(e))
                item.restart.connect(() => {
                    if (backend.running) {
                        j.reiniciar = true
                        backend.running = false
                    } else backend.running = true
                })
            }
        }
    }

    // ===== Aspecto =====
    function rgba(c, a) {
        return "rgba(" + Math.round(c.r * 255) + "," + Math.round(c.g * 255) + "," + Math.round(c.b * 255) + "," + a + ")"
    }
    function qc(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }     // para propiedades color (rgba() en texto solo vale en Canvas)
    readonly property color colorRed: j.estado === "error" ? "#ff5555" : j.tema.primary
    readonly property bool encima: sensor.hovered

    implicitWidth: 10 + red.width + 6 + texto.implicitWidth + 12
    implicitHeight: 30
    radius: height / 2
    color: j.qc(j.colorRed, j.encima ? 0.22 : 0.12)
    border.color: j.qc(j.colorRed, 0.35)
    border.width: 1
    Behavior on implicitWidth { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }

    HoverHandler { id: sensor }
    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: panel.visible ? j.ocultar() : j.mostrar()
    }

    // Red: 7 nodos y sus conexiones (coordenadas en un lienzo de 36 × 22)
    readonly property var nodos: [[3, 11], [11, 4], [11, 18], [19, 11], [27, 4], [27, 18], [34, 11]]
    readonly property var aristas: [[0, 1], [0, 2], [1, 3], [2, 3], [1, 4], [2, 5], [3, 4], [3, 5], [4, 6], [5, 6]]
    property real t: 0                     // segundos
    property real inicioReposo: Date.now()
    property var pulsos: []                // señales que viajan: { a, b, p }

    function vecinos(n) {
        var v = []
        j.aristas.forEach(e => { if (e[0] === n) v.push(e[1]); else if (e[1] === n) v.push(e[0]) })
        return v
    }
    function avanzarPulsos(cuantos, paso) {
        var l = j.pulsos.slice()
        while (l.length < cuantos) {
            var a = Math.floor(Math.random() * j.nodos.length)
            var v = j.vecinos(a)
            l.push({ a: a, b: v[Math.floor(Math.random() * v.length)], p: Math.random() * 0.5 })
        }
        l = l.slice(0, cuantos)
        l.forEach(q => {
            q.p += paso
            if (q.p >= 1) {
                var v = j.vecinos(q.b).filter(n => n !== q.a)
                q.a = q.b
                q.b = v.length ? v[Math.floor(Math.random() * v.length)] : j.vecinos(q.a)[0]
                q.p = 0
            }
        })
        j.pulsos = l
    }

    Timer {
        id: reloj
        interval: j.estado === "reposo" || j.estado === "error" ? 250 : 66
        repeat: true
        triggeredOnStart: true
        // En reposo, tras 30 s, se queda quieta: ningún fotograma más
        running: j.visible && (j.estado !== "reposo" || Date.now() - j.inicioReposo < 30000)
        onTriggered: {
            j.t += interval / 1000
            if (j.estado === "pensando") j.avanzarPulsos(4, 0.16)
            else if (j.estado === "respondiendo") j.avanzarPulsos(2, 0.1)
            else j.pulsos = []
            if (j.estado === "reposo" && Date.now() - j.inicioReposo >= 30000) running = false
            red.requestPaint()
        }
    }

    Canvas {
        id: red
        x: 10
        anchors.verticalCenter: parent.verticalCenter
        width: 36
        height: 22
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var c = j.colorRed, t = j.t, e = j.estado
            var base = e === "reposo" ? 0.55 + 0.2 * Math.sin(t * 1.3)
                : e === "error" ? (Math.floor(t * 2) % 2 === 0 ? 0.9 : 0.45) : 0.8

            ctx.lineWidth = 1
            ctx.strokeStyle = j.rgba(c, base * 0.4)
            ctx.beginPath()
            j.aristas.forEach(a => {
                ctx.moveTo(j.nodos[a[0]][0], j.nodos[a[0]][1])
                ctx.lineTo(j.nodos[a[1]][0], j.nodos[a[1]][1])
            })
            ctx.stroke()

            // Señales que viajan (pensando, respondiendo)
            j.pulsos.forEach(q => {
                var A = j.nodos[q.a], B = j.nodos[q.b]
                ctx.fillStyle = j.rgba(c, 1)
                ctx.beginPath()
                ctx.arc(A[0] + (B[0] - A[0]) * q.p, A[1] + (B[1] - A[1]) * q.p, 1.5, 0, Math.PI * 2)
                ctx.fill()
            })

            j.nodos.forEach((n, i) => {
                var r = 1.8, a = base
                if (e === "escuchando") {           // onda que recorre la red de izquierda a derecha
                    var o = Math.max(0, Math.sin(t * 6 - n[0] * 0.3))
                    r = 1.6 + 1.3 * o; a = 0.5 + 0.5 * o
                } else if (e === "respondiendo") {  // ondas que salen del centro
                    var d = Math.hypot(n[0] - 19, n[1] - 11)
                    var w = Math.max(0, Math.sin(t * 5 - d * 0.35))
                    r = 1.7 + 0.9 * w; a = 0.55 + 0.45 * w
                } else if (e === "pensando") {
                    r = 1.6 + 0.4 * Math.sin(t * 3 + i)
                }
                ctx.fillStyle = j.rgba(c, a)
                ctx.beginPath()
                ctx.arc(n[0], n[1], r, 0, Math.PI * 2)
                ctx.fill()
            })
        }
    }
    Connections {
        target: j
        function onColorRedChanged() { red.requestPaint() }
    }

    Text {
        id: texto
        anchors.left: red.right
        anchors.leftMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        text: j.encima ? "Jarvis · " + j.nombres[j.estado] : "Jarvis"
        font.family: j.s ? j.s.fuente : "sans-serif"
        font.pixelSize: 12
        font.bold: true
        color: j.estado === "error" ? "#ff8a80" : j.tema.surfaceText
    }
}
