import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    implicitWidth: 440
    implicitHeight: 542
    property color accent: "#89dad9"
    property color surface: "#10181e"
    property color ink: "#e4edf2"
    property bool ready: false
    property bool busy: false
    property bool voice: false
    property string stage: "reposo"
    property string challenge: ""
    property string prompt: ""
    property string token: ""
    property bool streaming: false
    signal dispatch(string data)
    signal dismiss
    signal restart
    signal stateChangedByBackend(string value)
    color: surface
    border.color: Qt.alpha(accent, 0.36)
    radius: 18
    clip: true

    function focusInput() {
        edit.forceActiveFocus();
    }
    function append(role, message) {
        if (messages.count >= 60)
            messages.remove(0);
        messages.append({
            who: role,
            body: String(message)
        });
        Qt.callLater(function () {
            chat.positionViewAtEnd();
        });
    }
    function clearPrompt() {
        challenge = "";
        prompt = "";
        token = "";
        secret.clear();
    }
    function reset() {
        clearPrompt();
        busy = false;
        streaming = false;
        ready = false;
        stage = "reposo";
        stateChangedByBackend(stage);
    }
    function ask(value) {
        if (!ready || busy || !value.trim())
            return;
        value = value.trim();
        streaming = false;
        busy = true;
        append("Tú", value);
        dispatch(JSON.stringify({
            kind: "request",
            text: value,
            voice: voice
        }) + "\n");
        edit.clear();
    }
    function reply(cancel) {
        if (!token)
            return;
        const result = cancel ? null : (challenge === "capture" ? "capturar" : secret.text);
        const line = JSON.stringify({
            kind: "reply",
            token: token,
            text: result
        }) + "\n";
        clearPrompt();
        dispatch(line);
    }
    function receive(line) {
        let obj;
        try {
            obj = JSON.parse(line);
        } catch (_) {
            return;
        }
        if (obj.kind === "ready") {
            ready = true;
            focusInput();
            return;
        }
        if (obj.kind === "clear") {
            messages.clear();
            return;
        }
        if (obj.kind === "state") {
            stage = obj.text;
            stateChangedByBackend(stage);
        } else if (obj.kind === "delta") {
            if (!streaming) {
                append("Friday", obj.text);
                streaming = true;
            } else {
                const idx = messages.count - 1;
                messages.setProperty(idx, "body", (messages.get(idx).body + obj.text).slice(0, 24000));
                chat.positionViewAtEnd();
            }
        } else if (["confirm", "capture", "secret"].indexOf(obj.kind) >= 0) {
            challenge = obj.kind;
            prompt = obj.text;
            token = obj.token;
            if (challenge !== "capture")
                secret.forceActiveFocus();
        } else if (obj.kind === "done") {
            clearPrompt();
            busy = false;
            streaming = false;
            stage = "reposo";
            stateChangedByBackend(stage);
            focusInput();
        } else if (["notice", "message", "error"].indexOf(obj.kind) >= 0) {
            streaming = false;
            append(obj.kind === "message" ? "Friday" : "Aviso", obj.text);
        }
    }
    Keys.onEscapePressed: root.dismiss()
    ListModel {
        id: messages
    }
    component Action: Button {
        id: btn
        property bool marked: false
        implicitHeight: 32
        implicitWidth: label.implicitWidth + 22
        focusPolicy: Qt.StrongFocus
        opacity: enabled ? 1 : 0.48
        background: Rectangle {
            color: btn.marked ? root.accent : Qt.alpha(root.accent, btn.hovered ? 0.17 : 0.07)
            radius: 10
            border.width: 1
            border.color: Qt.alpha(root.accent, btn.activeFocus ? 0.95 : 0.18)
        }
        contentItem: Text {
            id: label
            text: btn.text
            textFormat: Text.PlainText
            font.pixelSize: 12
            font.weight: Font.Medium
            color: btn.marked ? root.surface : root.ink
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
    }
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 12
        RowLayout {
            spacing: 10
            Rectangle {
                width: 9
                height: 9
                radius: 5
                color: root.ready ? root.accent : "#eeb979"
            }
            Text {
                text: "FRIDAY"
                color: root.ink
                font.pixelSize: 16
                font.bold: true
                font.letterSpacing: 2
            }
            Text {
                Layout.fillWidth: true
                text: root.ready ? (root.busy ? root.stage : "en reposo") : "sin conexión"
                color: Qt.alpha(root.ink, 0.72)
                font.pixelSize: 12
            }
            Action {
                text: root.voice ? "Voz activa" : "Voz apagada"
                marked: root.voice
                onClicked: root.voice = !root.voice
            }
            Action {
                text: "×"
                Accessible.name: "Ocultar panel"
                onClicked: root.dismiss()
            }
        }
        Rectangle {
            Layout.fillWidth: true
            height: 1
            color: Qt.alpha(root.ink, 0.11)
        }
        ListView {
            id: chat
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 12
            model: messages
            ScrollBar.vertical: ScrollBar {
                width: 6
            }
            delegate: Column {
                required property string who
                required property string body
                width: chat.width - 12
                spacing: 4
                Text {
                    text: parent.who
                    font.pixelSize: 12
                    font.bold: true
                    color: parent.who === "Aviso" ? "#f0b37d" : (parent.who === "Tú" ? Qt.alpha(root.ink, 0.68) : root.accent)
                }
                TextEdit {
                    text: parent.body
                    textFormat: TextEdit.PlainText
                    color: root.ink
                    font.pixelSize: 14
                    wrapMode: TextEdit.Wrap
                    width: parent.width
                    readOnly: true
                    selectByMouse: true
                }
            }
            Column {
                width: parent.width
                anchors.verticalCenter: parent.verticalCenter
                visible: !messages.count
                spacing: 12
                Text {
                    text: "¿En qué puedo ayudarle, señor?"
                    width: parent.width
                    wrapMode: Text.Wrap
                    color: root.ink
                    font.pixelSize: 21
                    font.weight: Font.Medium
                }
                Text {
                    text: "Pruebe una función local o escriba una pregunta. La cámara y el micrófono solo se activan con su permiso."
                    width: parent.width
                    wrapMode: Text.Wrap
                    color: Qt.alpha(root.ink, 0.72)
                    font.pixelSize: 14
                    lineHeight: 1.25
                }
            }
        }
        Flow {
            visible: !root.challenge
            Layout.fillWidth: true
            Layout.preferredHeight: childrenRect.height
            spacing: 6
            Repeater {
                model: [["Probar voz", "/lab hablar"], ["Rostro", "/lab reconocer --modo cara"], ["Quién habla", "/lab reconocer --modo voz"], ["Registrar", "/lab registrar "], ["Wi-Fi", "/lab wifi"], ["Bluetooth", "/lab bt"], ["Predecir", "/lab eventos "], ["Estado", "/lab estado"], ["Proyecto", "/proyecto"], ["Ayuda", "/ayuda"]]
                delegate: Action {
                    required property var modelData
                    text: modelData[0]
                    enabled: root.ready && !root.busy
                    onClicked: {
                        if (modelData[1].endsWith(" ")) {
                            edit.text = modelData[1] + (modelData[0] === "Predecir" ? "110101" : "");
                            edit.cursorPosition = edit.length;
                            edit.forceActiveFocus();
                            if (modelData[0] === "Predecir")
                                edit.select(modelData[1].length, edit.length);
                        } else
                            root.ask(modelData[1]);
                    }
                }
            }
        }
        ColumnLayout {
            visible: root.challenge !== ""
            Layout.fillWidth: true
            Text {
                text: "Autorización local"
                color: root.accent
                font.bold: true
                font.pixelSize: 13
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(128, question.implicitHeight)
                Text {
                    id: question
                    text: root.prompt
                    color: root.ink
                    textFormat: Text.PlainText
                    font.pixelSize: 13
                    wrapMode: Text.Wrap
                    width: root.width - 55
                }
            }
            TextField {
                id: secret
                Layout.fillWidth: true
                visible: root.challenge !== "capture"
                echoMode: root.challenge === "secret" ? TextInput.Password : TextInput.Normal
                inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhSensitiveData
                maximumLength: 256
                color: root.ink
                background: Rectangle {
                    color: Qt.alpha(root.ink, 0.08)
                    radius: 7
                }
                onAccepted: root.reply(false)
            }
            RowLayout {
                Action {
                    text: "Cancelar"
                    onClicked: root.reply(true)
                }
                Action {
                    text: root.challenge === "capture" ? "Capturar" : "Continuar"
                    marked: true
                    onClicked: root.reply(false)
                }
            }
        }
        RowLayout {
            visible: !root.challenge
            Layout.fillWidth: true
            TextField {
                id: edit
                objectName: "consulta"
                Layout.fillWidth: true
                implicitHeight: 41
                maximumLength: 4000
                placeholderText: root.busy ? "Procesando…" : "Pregunta o escribe /ayuda"
                placeholderTextColor: Qt.alpha(root.ink, 0.62)
                enabled: root.ready && !root.busy
                color: root.ink
                font.pixelSize: 14
                background: Rectangle {
                    radius: 10
                    color: Qt.alpha(root.ink, 0.055)
                    border.color: Qt.alpha(root.accent, edit.activeFocus ? 0.78 : 0.2)
                }
                onAccepted: root.ask(text)
            }
            Action {
                text: !root.ready ? "Reintentar" : root.busy ? "Detener" : "Enviar"
                marked: root.ready && !root.busy
                onClicked: {
                    if (root.busy || !root.ready)
                        root.restart();
                    else
                        root.ask(edit.text);
                }
            }
        }
    }
}
