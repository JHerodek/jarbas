import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Configurações: motores de IA, voz, privacidade e atalhos. Só chama os controladores
// `settings` e `voiceSettings`; a chave do Gemini nunca volta para a tela.
AppDialog {
    id: dialog
    objectName: "settingsPopup"

    readonly property var st: typeof settings === "undefined" ? null : settings
    // Controlador da voz; ausente em telas de teste que não o registram.
    readonly property var vs: typeof voiceSettings === "undefined" ? null : voiceSettings
    readonly property bool hasObserve: typeof observe !== "undefined"
    // Controlador do chat: dono do interruptor do Claude (o roteador e o seletor de motor).
    readonly property var ct: typeof chat === "undefined" ? null : chat
    signal clearObserveRequested()

    title: "Configurações"
    subtitle: "Tudo fica guardado só neste computador."
    dialogWidth: 600

    onOpened: {
        modelField.text = st ? st.geminiModel : ""
        gemmaField.text = st ? st.gemmaModel : ""
        keyField.text = ""
        if (vs) voiceBox.currentIndex = voiceBox.indexOfValue(vs.ttsVoice)
    }

    component SectionTitle: Text {
        Layout.fillWidth: true
        Layout.topMargin: Theme.s3
        color: Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontXs
        font.weight: Font.DemiBold
        font.letterSpacing: 0.6
        font.capitalization: Font.AllUppercase
    }
    component Card: Rectangle {
        default property alias body: inner.data
        Layout.fillWidth: true
        implicitHeight: inner.implicitHeight + Theme.s4 * 2
        radius: Theme.rLg
        color: Theme.bg
        border.color: Theme.border
        ColumnLayout {
            id: inner
            anchors.fill: parent
            anchors.margins: Theme.s4
            spacing: Theme.s3
        }
    }

    SectionTitle { text: "Motores de IA"; Layout.topMargin: 0 }
    Card {
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.s2
            Icon { name: "shield"; size: 16; color: Theme.success }
            Text {
                objectName: "claudeAuth"
                Layout.fillWidth: true
                text: "Claude: " + (dialog.st ? dialog.st.claudeAuth : "")
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSm + 1
                wrapMode: Text.WordWrap
            }
            AppButton {
                objectName: "claudeLogin"
                text: "Entrar no Claude"
                compact: true
                enabled: dialog.st !== null
                onClicked: dialog.st.openClaudeLogin()
            }
        }
        CheckBox {
            id: claudeSwitch
            objectName: "claudeEnabledSwitch"
            Layout.fillWidth: true
            text: "Usar o Claude"
            enabled: dialog.ct !== null
            checked: dialog.ct ? dialog.ct.claudeEnabled : true
            onToggled: dialog.ct.setClaudeEnabled(checked)
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontMd
            indicator: Rectangle {
                x: claudeSwitch.leftPadding
                anchors.verticalCenter: parent.verticalCenter
                width: 18
                height: 18
                radius: 5
                color: claudeSwitch.checked ? Theme.accent : "transparent"
                border.width: claudeSwitch.visualFocus ? 2 : 1.5
                border.color: claudeSwitch.checked || claudeSwitch.visualFocus
                              ? Theme.accent : Theme.borderStrong
                Icon {
                    anchors.centerIn: parent
                    visible: claudeSwitch.checked
                    name: "check"
                    size: 14
                    strokeWidth: 2.4
                    color: Theme.accentText
                }
            }
            contentItem: ColumnLayout {
                spacing: 0
                Text {
                    leftPadding: claudeSwitch.indicator.width + Theme.s3
                    text: claudeSwitch.text
                    color: Theme.text
                    font: claudeSwitch.font
                }
                Text {
                    Layout.fillWidth: true
                    leftPadding: claudeSwitch.indicator.width + Theme.s3
                    text: "Desligado, o Jarbas não chama o Claude e usa o Gemini e a IA local."
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSm
                    wrapMode: Text.WordWrap
                }
            }
        }
        Text {
            objectName: "claudeLoginMessage"
            Layout.fillWidth: true
            visible: text.length > 0
            text: dialog.st ? dialog.st.claudeLoginMessage : ""
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSm
            wrapMode: Text.WordWrap
        }

        FieldLabel { text: "Modelo do Gemini"; help: "Id do modelo na API do Google AI Studio." }
        AppTextField {
            id: modelField
            objectName: "modelField"
            Layout.fillWidth: true
            placeholderText: "ex.: gemini-2.5-flash"
            text: dialog.st ? dialog.st.geminiModel : ""
        }

        FieldLabel {
            text: "Chave da API do Gemini"
            help: dialog.st && dialog.st.geminiKeySaved
                  ? "Há uma chave guardada. Deixe vazio para mantê-la."
                  : "Nenhuma chave guardada. Sem ela, o Gemini fica desligado."
        }
        AppTextField {
            id: keyField
            objectName: "keyField"
            Layout.fillWidth: true
            echoMode: TextInput.Password
            placeholderText: dialog.st && dialog.st.geminiKeySaved ? "••••••••••••" : "Cole a chave"
        }

        FieldLabel { text: "Modelo da IA local"; help: "Apelido do modelo no Foundry Local (ex.: qwen3-4b), usado offline." }
        AppTextField {
            id: gemmaField
            objectName: "gemmaField"
            Layout.fillWidth: true
            placeholderText: "ex.: gemma4:e4b"
            text: dialog.st ? dialog.st.gemmaModel : ""
        }
    }

    SectionTitle { text: "Voz" }
    Card {
        FieldLabel { text: "Voz do Jarbas" }
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.s2
            ComboBox {
                id: voiceBox
                objectName: "voiceBox"
                Layout.fillWidth: true
                implicitHeight: Theme.controlHeight + 2
                model: dialog.vs ? dialog.vs.voiceOptions : []
                textRole: "label"
                valueRole: "id"
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontMd
                Component.onCompleted: if (dialog.vs) currentIndex = indexOfValue(dialog.vs.ttsVoice)
                contentItem: Text {
                    leftPadding: Theme.s3
                    text: voiceBox.displayText
                    font: voiceBox.font
                    color: Theme.text
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }
                indicator: Icon {
                    x: voiceBox.width - width - Theme.s3
                    anchors.verticalCenter: parent.verticalCenter
                    name: "chevron"
                    size: 14
                    color: Theme.textMuted
                }
                background: Rectangle {
                    radius: Theme.rMd
                    color: Theme.surface
                    border.width: voiceBox.visualFocus ? 2 : 1
                    border.color: voiceBox.visualFocus ? Theme.accent : Theme.border
                }
            }
            AppButton {
                objectName: "voiceDownloadButton"
                text: "Baixar"
                iconName: "arrowDown"
                // Só para voz Piper ainda não baixada, e um download por vez.
                visible: dialog.vs !== null
                         && dialog.vs.downloadedVoices.indexOf(voiceBox.currentValue) < 0
                enabled: dialog.vs !== null && dialog.vs.downloadingVoice === ""
                onClicked: dialog.vs.downloadVoice(voiceBox.currentValue)
            }
            AppButton {
                objectName: "voicePreviewButton"
                text: "Ouvir"
                iconName: "play"
                onClicked: dialog.vs.previewVoice(voiceBox.currentValue)
            }
        }
        Text {
            objectName: "voiceStatus"
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            visible: text.length > 0
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSm
            // Relê ao trocar a voz, ao terminar um download e ao mudar a mensagem.
            text: {
                if (!dialog.vs) return ""
                dialog.vs.downloadedVoices
                dialog.vs.downloadingVoice
                var parts = [dialog.vs.statusOf(voiceBox.currentValue)]
                var option = dialog.vs.voiceOptions[voiceBox.currentIndex]
                if (option && option.credit) parts.push(option.credit)
                if (dialog.vs.message) parts.push(dialog.vs.message)
                return parts.filter(function (p) { return p.length > 0 }).join(" ")
            }
        }
    }

    SectionTitle { text: "Privacidade"; visible: dialog.hasObserve }
    Card {
        visible: dialog.hasObserve
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.s3
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    text: "Dados da observação"
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontMd
                }
                Text {
                    Layout.fillWidth: true
                    text: "Eventos, resumos e sessões guardados no banco local."
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSm
                    wrapMode: Text.WordWrap
                }
            }
            AppButton {
                objectName: "observeClear"
                text: "Apagar dados…"
                iconName: "trash"
                onClicked: dialog.clearObserveRequested()
            }
        }
    }

    SectionTitle { text: "Atalhos de teclado" }
    Card {
        GridLayout {
            Layout.fillWidth: true
            columns: 2
            columnSpacing: Theme.s4
            rowSpacing: Theme.s2
            Repeater {
                model: [
                    ["Nova conversa", "Ctrl+N"],
                    ["Mostrar ou ocultar a barra lateral", "Ctrl+B"],
                    ["Mostrar ou ocultar os widgets", "Ctrl+J"],
                    ["Ir para a caixa de mensagem", "Ctrl+L"],
                    ["Abrir as configurações", "Ctrl+,"],
                    ["Enviar / quebrar linha", "Enter / Shift+Enter"],
                    ["Parar a resposta", "Esc"],
                    ["Falar (segurar)", typeof voice !== "undefined" && voice ? voice.talkKeyName : "F4"]
                ]
                delegate: RowLayout {
                    required property var modelData
                    Layout.columnSpan: 2
                    Layout.fillWidth: true
                    Text {
                        Layout.fillWidth: true
                        text: modelData[0]
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSm + 1
                    }
                    Rectangle {
                        implicitWidth: keyText.implicitWidth + Theme.s2 * 2
                        implicitHeight: 22
                        radius: Theme.rSm
                        color: Theme.surfaceRaised
                        border.color: Theme.border
                        Text {
                            id: keyText
                            anchors.centerIn: parent
                            text: modelData[1]
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.fontXs
                        }
                    }
                }
            }
        }
    }

    actions: [
        AppButton {
            text: "Cancelar"
            variant: "ghost"
            onClicked: dialog.close()
        },
        AppButton {
            objectName: "saveSettings"
            text: "Salvar alterações"
            variant: "primary"
            onClicked: {
                if (dialog.st) {
                    dialog.st.save(modelField.text, keyField.text)
                    dialog.st.saveGemma(gemmaField.text)
                }
                if (dialog.vs) dialog.vs.saveVoice(voiceBox.currentValue)
                keyField.text = ""
                dialog.close()
            }
        }
    ]
}
