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
    property bool showWidgets: false

    onActiveChanged: {
        // Se a janela perde o foco, a tecla pode ser solta sem avisar: encerra a gravação.
        if (!active) voice.stopListening()
    }

    ColumnLayout {
        id: layout
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8
        // Push-to-talk: segurar a tecla da configuração (padrão F4) grava, soltar encerra.
        focus: true
        Keys.onPressed: function (event) {
            if (event.key === voice.talkKey && !event.isAutoRepeat) {
                voice.startListening()
                event.accepted = true
            }
        }
        Keys.onReleased: function (event) {
            if (event.key === voice.talkKey && !event.isAutoRepeat) {
                voice.stopListening()
                event.accepted = true
            }
        }

        EnergyOrb {
            id: face
            objectName: "face"
            Layout.fillWidth: true
            Layout.preferredHeight: 260
            faceState: chat.faceState
            amplitude: chat.amplitude
            viseme: chat.viseme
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

            Label {
                objectName: "observeIndicator"
                visible: typeof observe !== "undefined" && observe.active
                text: typeof observe !== "undefined" ? observe.indicator : ""
                color: "#ff6b6b"
            }

            Button {
                objectName: "observeToggle"
                visible: typeof observe !== "undefined"
                text: typeof observe !== "undefined" && observe.active ? "Parar observação" : "Observar"
                onClicked: {
                    if (observe.active) { observe.toggle() } else { observePopup.open() }
                }
            }

            Button {
                objectName: "observeClear"
                visible: typeof observe !== "undefined"
                text: "Apagar observação"
                onClicked: observeConfirm.open()
            }

            Button {
                objectName: "widgetsToggle"
                text: root.showWidgets ? "Ocultar widgets" : "Widgets"
                onClicked: root.showWidgets = !root.showWidgets
            }

            Button {
                objectName: "automationsButton"
                text: "Automações"
                visible: typeof automations !== "undefined"
                onClicked: automationsPopup.open()
            }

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

        Popup {
            id: observePopup
            objectName: "observePopup"
            modal: true
            anchors.centerIn: Overlay.overlay
            ColumnLayout {
                spacing: 6
                Label { text: "O que observar" ; font.bold: true }
                CheckBox { id: srcHistorico; objectName: "observeSource_historico"; text: "Histórico do Jarbas"; checked: true }
                CheckBox { id: srcApps; objectName: "observeSource_apps"; text: "Apps e janelas (Windows)" }
                CheckBox { id: srcArquivos; objectName: "observeSource_arquivos"; text: "Arquivos e pastas" }
                CheckBox { id: srcNavegador; objectName: "observeSource_navegador"; text: "Navegador (Chrome)" }
                Label {
                    visible: srcArquivos.checked && folderRepeater.count > 0
                    text: "Pastas (só as permitidas)"
                }
                Repeater {
                    id: folderRepeater
                    model: typeof observe !== "undefined" ? observe.allowedFolders : []
                    CheckBox { objectName: "observeFolder"; text: modelData; checked: false }
                }
                Button {
                    objectName: "observeStartConfirm"
                    text: "Começar a observar"
                    onClicked: {
                        var sources = []
                        if (srcHistorico.checked) sources.push("historico")
                        if (srcApps.checked) sources.push("apps")
                        if (srcArquivos.checked) sources.push("arquivos")
                        if (srcNavegador.checked) sources.push("navegador")
                        var folders = []
                        for (var i = 0; i < folderRepeater.count; i++) {
                            var box = folderRepeater.itemAt(i)
                            if (box && box.checked) folders.push(box.text)
                        }
                        observe.startWith(sources, folders)
                        observePopup.close()
                    }
                }
            }
        }

        Label {
            objectName: "observeNotice"
            Layout.fillWidth: true
            visible: typeof observe !== "undefined" && observe.notice.length > 0
            wrapMode: Text.WordWrap
            color: "#f0b400"
            text: typeof observe !== "undefined" ? observe.notice : ""
        }

        Dialog {
            id: observeConfirm
            objectName: "observeConfirm"
            title: "Apagar tudo o que foi observado?"
            modal: true
            standardButtons: Dialog.Yes | Dialog.No
            anchors.centerIn: Overlay.overlay
            onAccepted: observe.clearAll()
            Label {
                text: "Apaga os eventos, os resumos e as sessões, e desliga a observação. Não dá para desfazer."
                wrapMode: Text.WordWrap
                width: 360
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

        WidgetPanel {
            id: widgetPanel
            bridge: widgets
            views: widgetViews
            visible: root.showWidgets
            Layout.fillWidth: true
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
                text: voice.listening ? "Ouvindo…" : "Falar (" + voice.talkKeyName + ")"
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

        // Confirmação pedida por voz: vale o "sim" falado ou o botão.
        RowLayout {
            objectName: "voicePromptRow"
            Layout.fillWidth: true
            visible: chat.voicePrompt.length > 0
            spacing: 8

            Label {
                objectName: "voicePromptText"
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: "#e6edf3"
                text: chat.voicePrompt
            }
            Button {
                objectName: "voiceNoButton"
                text: "Não"
                onClicked: chat.cancelVoice()
            }
            Button {
                objectName: "voiceYesButton"
                text: "Sim"
                onClicked: chat.confirmVoice()
            }
        }

        // Modo mãos livres: o microfone fica aberto enquanto este aviso aparece.
        Label {
            objectName: "wakeIndicator"
            Layout.fillWidth: true
            visible: wake !== null && (wake.active || wake.error.length > 0)
            color: wake !== null && wake.error.length > 0 ? "#f0b400" : "#9fd3ff"
            wrapMode: Text.WordWrap
            text: wake === null ? ""
                : wake.error.length > 0 ? wake.error
                : wake.listening ? "Ouvindo o comando…"
                : "Microfone aberto: diga \u201cJarbas\u201d para falar."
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

    AutomationsPopup {
        id: automationsPopup
        controller: typeof automations === "undefined" ? null : automations
    }

    Popup {
        id: settingsPopup
        objectName: "settingsPopup"
        // Controlador da voz; ausente em telas de teste que não o registram.
        readonly property var vs: typeof voiceSettings === "undefined" ? null : voiceSettings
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

            Label { text: "Voz do Jarbas" }
            RowLayout {
                Layout.fillWidth: true
                ComboBox {
                    id: voiceBox
                    objectName: "voiceBox"
                    Layout.fillWidth: true
                    model: settingsPopup.vs ? settingsPopup.vs.voiceOptions : []
                    textRole: "label"
                    valueRole: "id"
                    Component.onCompleted: if (settingsPopup.vs) currentIndex = indexOfValue(settingsPopup.vs.ttsVoice)
                }
                Button {
                    objectName: "voiceDownloadButton"
                    text: "Baixar"
                    // Só para voz Piper ainda não baixada, e um download por vez.
                    visible: settingsPopup.vs !== null
                             && settingsPopup.vs.downloadedVoices.indexOf(voiceBox.currentValue) < 0
                    enabled: settingsPopup.vs !== null && settingsPopup.vs.downloadingVoice === ""
                    onClicked: settingsPopup.vs.downloadVoice(voiceBox.currentValue)
                }
                Button {
                    objectName: "voicePreviewButton"
                    text: "Ouvir"
                    onClicked: settingsPopup.vs.previewVoice(voiceBox.currentValue)
                }
            }
            Label {
                objectName: "voiceStatus"
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                visible: text.length > 0
                color: "#9fd3ff"
                // Relê ao trocar a voz, ao terminar um download e ao mudar a mensagem.
                text: {
                    if (!settingsPopup.vs) return ""
                    settingsPopup.vs.downloadedVoices
                    settingsPopup.vs.downloadingVoice
                    var parts = [settingsPopup.vs.statusOf(voiceBox.currentValue)]
                    var option = settingsPopup.vs.voiceOptions[voiceBox.currentIndex]
                    if (option && option.credit) parts.push(option.credit)
                    if (settingsPopup.vs.message) parts.push(settingsPopup.vs.message)
                    return parts.filter(function (p) { return p.length > 0 }).join(" ")
                }
            }

            Label {
                objectName: "claudeAuth"
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: "Claude: " + settings.claudeAuth
            }

            Button {
                objectName: "claudeLogin"
                text: "Entrar no Claude"
                onClicked: settings.openClaudeLogin()
            }

            Label {
                objectName: "claudeLoginMessage"
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                visible: text.length > 0
                color: "#9fd3ff"
                text: settings.claudeLoginMessage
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
                        if (settingsPopup.vs) settingsPopup.vs.saveVoice(voiceBox.currentValue)
                        keyField.text = ""
                        settingsPopup.close()
                    }
                }
            }
        }
    }
}
