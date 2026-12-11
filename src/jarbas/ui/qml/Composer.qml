import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Caixa de mensagem: texto em várias linhas (Enter envia, Shift+Enter quebra a linha),
// escolha do motor, microfone e enviar/parar.
Rectangle {
    id: composer

    readonly property bool hasVoice: typeof voice !== "undefined" && voice !== null
    readonly property bool canSend: !chat.busy && input.text.trim().length > 0
    property alias text: input.text

    function send() {
        if (!composer.canSend) return
        chat.send(input.text)
        input.text = ""
    }
    function focusInput() { input.forceActiveFocus() }

    implicitHeight: column.implicitHeight + Theme.s3 * 2
    radius: Theme.rXl
    color: Theme.surface
    border.width: 1
    border.color: input.activeFocus ? Theme.borderStrong : Theme.border
    Behavior on border.color { ColorAnimation { duration: Theme.durFast } }

    ColumnLayout {
        id: column
        anchors.fill: parent
        anchors.margins: Theme.s3
        anchors.leftMargin: Theme.s4
        spacing: Theme.s2

        ScrollView {
            id: inputScroll
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(Math.max(input.implicitHeight, 28), 200)
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            TextArea {
                id: input
                objectName: "input"
                placeholderText: "Pergunte ou peça algo ao Jarbas"
                placeholderTextColor: Theme.textFaint
                wrapMode: TextArea.Wrap
                color: Theme.text
                selectionColor: Theme.accent
                selectedTextColor: Theme.accentText
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontMd + 1
                padding: 0
                topPadding: Theme.s1
                background: null
                focus: true
                Accessible.name: "Mensagem para o Jarbas"

                Keys.onPressed: function (event) {
                    if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                            && !(event.modifiers & Qt.ShiftModifier)) {
                        composer.send()
                        event.accepted = true
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.s1

            ComboBox {
                id: modeBox
                objectName: "modeBox"
                // Sem "claude" enquanto ele está desligado nas Configurações.
                model: chat.engineModes
                currentIndex: Math.max(0, model.indexOf(chat.engineMode))
                onActivated: chat.setEngineMode(currentText)
                displayText: Theme.engineName(currentText)
                hoverEnabled: true
                implicitHeight: 30
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSm + 1
                Accessible.name: "Motor de IA: " + displayText
                ToolTip.visible: hovered && !popup.visible
                ToolTip.delay: 600
                ToolTip.text: "Motor de IA · " + Theme.engineHint(currentText, chat.autoHint)

                contentItem: Text {
                    leftPadding: Theme.s3
                    rightPadding: modeBox.indicator.width + Theme.s1
                    text: modeBox.displayText
                    font: modeBox.font
                    color: modeBox.hovered ? Theme.text : Theme.textMuted
                    verticalAlignment: Text.AlignVCenter
                }
                indicator: Icon {
                    x: modeBox.width - width - Theme.s2
                    anchors.verticalCenter: parent.verticalCenter
                    name: "chevron"
                    size: 14
                    color: Theme.textMuted
                }
                background: Rectangle {
                    radius: Theme.rMd
                    color: modeBox.pressed ? Theme.surfacePressed
                           : modeBox.hovered ? Theme.surfaceHover : "transparent"
                    border.width: modeBox.visualFocus ? 2 : 0
                    border.color: Theme.accent
                }
                delegate: ItemDelegate {
                    id: option
                    required property var modelData
                    required property int index
                    width: ListView.view ? ListView.view.width : 240
                    hoverEnabled: true
                    highlighted: modeBox.highlightedIndex === index
                    contentItem: ColumnLayout {
                        spacing: 0
                        RowLayout {
                            Text {
                                Layout.fillWidth: true
                                text: Theme.engineName(option.modelData)
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.fontMd
                            }
                            Icon {
                                visible: modeBox.currentIndex === option.index
                                name: "check"
                                size: 14
                                color: Theme.accent
                            }
                        }
                        Text {
                            text: Theme.engineHint(option.modelData, chat.autoHint)
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.fontXs
                        }
                    }
                    background: Rectangle {
                        radius: Theme.rSm
                        color: option.highlighted || option.hovered ? Theme.surfaceHover : "transparent"
                    }
                }
                popup: Popup {
                    y: -implicitHeight - Theme.s1
                    width: 280
                    padding: Theme.s1
                    implicitHeight: contentItem.implicitHeight + Theme.s1 * 2
                    contentItem: ListView {
                        clip: true
                        implicitHeight: contentHeight
                        model: modeBox.popup.visible ? modeBox.delegateModel : null
                        currentIndex: modeBox.highlightedIndex
                    }
                    background: Rectangle {
                        radius: Theme.rLg
                        color: Theme.surfaceRaised
                        border.color: Theme.border
                    }
                }
            }

            Item { Layout.fillWidth: true }

            IconButton {
                id: talkButton
                objectName: "talkButton"
                visible: composer.hasVoice
                iconName: "mic"
                active: composer.hasVoice && voice.listening
                iconColor: active ? Theme.danger : Theme.textMuted
                text: composer.hasVoice
                      ? (voice.listening ? "Ouvindo…" : "Falar (" + voice.talkKeyName + ")") : ""
                ToolTip.text: composer.hasVoice
                              ? (voice.listening ? "Ouvindo… solte para enviar"
                                                 : "Segure para falar  ·  ou segure " + voice.talkKeyName)
                              : ""
                enabled: !chat.busy
                onPressed: voice.startListening()
                onReleased: voice.stopListening()

                Rectangle {
                    anchors.fill: parent
                    radius: Theme.rMd
                    color: "transparent"
                    border.color: Theme.danger
                    border.width: 2
                    visible: talkButton.active
                    SequentialAnimation on opacity {
                        running: talkButton.active
                        loops: Animation.Infinite
                        NumberAnimation { from: 1; to: 0.3; duration: 600 }
                        NumberAnimation { from: 0.3; to: 1; duration: 600 }
                    }
                }
            }

            Button {
                id: sendButton
                objectName: "sendButton"
                visible: !chat.busy
                text: "Enviar"
                enabled: composer.canSend
                hoverEnabled: true
                implicitWidth: 32
                implicitHeight: 32
                padding: 0
                Accessible.name: "Enviar mensagem"
                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "Enviar  ·  Enter"
                onClicked: composer.send()
                contentItem: Item {
                    Icon {
                        anchors.centerIn: parent
                        name: "send"
                        size: 18
                        strokeWidth: 2.2
                        color: sendButton.enabled ? Theme.accentText : Theme.textFaint
                    }
                }
                background: Rectangle {
                    radius: Theme.rMd
                    color: !sendButton.enabled ? Theme.surfaceRaised
                           : sendButton.down ? Theme.accentPressed
                           : sendButton.hovered ? Theme.accentHover : Theme.accent
                    border.width: sendButton.visualFocus ? 2 : 0
                    border.color: Theme.text
                }
            }

            Button {
                id: stopButton
                objectName: "stopButton"
                visible: chat.busy
                text: "Parar"
                hoverEnabled: true
                implicitWidth: 32
                implicitHeight: 32
                padding: 0
                Accessible.name: "Parar a resposta"
                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "Parar a resposta  ·  Esc"
                onClicked: chat.stop()
                contentItem: Item {
                    Icon { anchors.centerIn: parent; name: "stop"; size: 16; color: Theme.bg }
                }
                background: Rectangle {
                    radius: Theme.rMd
                    color: stopButton.hovered ? "#ffffff" : Theme.text
                }
            }
        }
    }
}
