import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: root
    objectName: "mainWindow"
    width: 480
    height: 640
    visible: true
    title: "Jarbas"
    color: "#0b0f14"

    onActiveChanged: {
        // Se a janela perde o foco, a tecla pode ser solta sem avisar: encerra a gravação.
        if (!active) voice.stopListening()
    }

    ColumnLayout {
        id: layout
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8
        // Push-to-talk: segurar F4 grava, soltar encerra (o botão "Falar" faz o mesmo).
        focus: true
        Keys.onPressed: function (event) {
            if (event.key === Qt.Key_F4 && !event.isAutoRepeat) {
                voice.startListening()
                event.accepted = true
            }
        }
        Keys.onReleased: function (event) {
            if (event.key === Qt.Key_F4 && !event.isAutoRepeat) {
                voice.stopListening()
                event.accepted = true
            }
        }

        NeuralFace {
            id: face
            objectName: "face"
            Layout.fillWidth: true
            Layout.preferredHeight: 220
            faceState: chat.faceState
            amplitude: chat.amplitude
            lowPower: chat.lowPower
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Label {
                objectName: "engineLabel"
                text: chat.engineLabel
                color: "#9fd3ff"
            }

            Item { Layout.fillWidth: true }

            Button {
                objectName: "settingsButton"
                text: "Configurações"
                onClicked: settingsPopup.open()
            }

            ComboBox {
                id: modeBox
                objectName: "modeBox"
                model: ["auto", "claude", "gemini", "gemma"]
                currentIndex: Math.max(0, model.indexOf(chat.engineMode))
                onActivated: chat.setEngineMode(currentText)
            }
        }

        Label {
            objectName: "notice"
            Layout.fillWidth: true
            visible: text.length > 0
            wrapMode: Text.WordWrap
            color: "#f0b400"
            text: chat.notice
        }

        ListView {
            id: history
            objectName: "history"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 6
            model: chat.messages
            delegate: Text {
                required property var modelData
                width: history.width
                wrapMode: Text.WordWrap
                color: modelData.role === "user" ? "#9fd3ff" : "#e6edf3"
                text: (modelData.role === "user" ? "Você: " : "Jarbas: ") + modelData.content
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            TextField {
                id: input
                objectName: "input"
                Layout.fillWidth: true
                placeholderText: "Digite uma mensagem"
                onAccepted: sendButton.clicked()
            }

            Button {
                id: talkButton
                objectName: "talkButton"
                text: voice.listening ? "Ouvindo…" : "Falar"
                enabled: !chat.busy
                onPressed: voice.startListening()
                onReleased: voice.stopListening()
            }

            Button {
                id: sendButton
                objectName: "sendButton"
                text: "Enviar"
                enabled: !chat.busy && input.text.trim().length > 0
                onClicked: {
                    chat.send(input.text)
                    input.text = ""
                }
            }
        }

        Label {
            objectName: "voiceError"
            Layout.fillWidth: true
            visible: voice.error.length > 0
            text: voice.error
            color: "#f0b400"
            wrapMode: Text.WordWrap
        }
    }

    Popup {
        id: confirmPopup
        objectName: "confirmPopup"
        anchors.centerIn: Overlay.overlay
        modal: true
        closePolicy: Popup.NoAutoClose
        visible: chat.pendingConfirm.length > 0
        padding: 16

        ColumnLayout {
            spacing: 12
            Label {
                objectName: "confirmText"
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: chat.pendingConfirm + "\n\nPermitir?"
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                Button {
                    objectName: "denyButton"
                    text: "Recusar"
                    onClicked: chat.answerConfirmation(false)
                }
                Button {
                    objectName: "allowButton"
                    text: "Permitir"
                    onClicked: chat.answerConfirmation(true)
                }
            }
        }
    }

    Popup {
        id: settingsPopup
        objectName: "settingsPopup"
        anchors.centerIn: Overlay.overlay
        modal: true
        padding: 16
        width: 420

        ColumnLayout {
            anchors.fill: parent
            spacing: 10

            Label { text: "Modelo do Gemini (id da API)" }
            TextField {
                id: modelField
                objectName: "modelField"
                Layout.fillWidth: true
                placeholderText: "defina o id do modelo"
                text: settings.geminiModel
            }

            Label {
                text: "Chave da API do Gemini: " + (settings.geminiKeySaved ? "guardada" : "não definida")
            }
            TextField {
                id: keyField
                objectName: "keyField"
                Layout.fillWidth: true
                echoMode: TextInput.Password
                placeholderText: "cole a chave (deixe vazio para manter a atual)"
            }

            Label { text: "Modelo do Gemma local (tag do Ollama)" }
            TextField {
                id: gemmaField
                objectName: "gemmaField"
                Layout.fillWidth: true
                placeholderText: "ex.: gemma4:e4b"
                text: settings.gemmaModel
            }

            Label {
                objectName: "claudeAuth"
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: "Claude: " + settings.claudeAuth
            }

            RowLayout {
                Layout.alignment: Qt.AlignRight
                Button {
                    text: "Fechar"
                    onClicked: settingsPopup.close()
                }
                Button {
                    objectName: "saveSettings"
                    text: "Salvar"
                    onClicked: {
                        settings.save(modelField.text, keyField.text)
                        settings.saveGemma(gemmaField.text)
                        keyField.text = ""
                        settingsPopup.close()
                    }
                }
            }
        }
    }
}
