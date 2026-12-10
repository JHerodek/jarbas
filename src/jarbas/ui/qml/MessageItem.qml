import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Uma mensagem do chat. Do usuário: balão à direita. Do Jarbas: texto corrido com Markdown,
// à esquerda, com o botão de copiar. A última resposta vazia mostra "pensando".
Item {
    id: item

    required property var modelData
    required property int index
    property bool streaming: false

    readonly property bool fromUser: modelData.role === "user"
    readonly property bool waiting: !fromUser && streaming && modelData.content.length === 0

    implicitHeight: fromUser ? userBubble.height : assistantBlock.implicitHeight
    Accessible.role: Accessible.StaticText
    Accessible.name: (fromUser ? "Você: " : "Jarbas: ") + modelData.content

    HoverHandler { id: hover }

    // Mensagem do usuário.
    Rectangle {
        id: userBubble
        visible: item.fromUser
        anchors.right: parent.right
        width: Math.min(userText.implicitWidth + Theme.s4 * 2, item.width * 0.8)
        height: userText.implicitHeight + Theme.s3 * 2 - 2
        radius: Theme.rXl - 4
        color: Theme.surfaceRaised
        border.color: Theme.border

        TextEdit {
            id: userText
            anchors.fill: parent
            anchors.leftMargin: Theme.s4
            anchors.rightMargin: Theme.s4
            anchors.topMargin: Theme.s3 - 1
            readOnly: true
            selectByMouse: true
            wrapMode: TextEdit.Wrap
            textFormat: TextEdit.PlainText
            text: item.fromUser ? item.modelData.content : ""
            color: Theme.text
            selectionColor: Theme.accent
            selectedTextColor: Theme.accentText
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontMd + 1
        }
    }

    // Resposta do Jarbas.
    RowLayout {
        id: assistantBlock
        visible: !item.fromUser
        width: parent.width
        spacing: Theme.s3

        Rectangle {
            Layout.alignment: Qt.AlignTop
            Layout.topMargin: 1
            width: 26
            height: 26
            radius: 13
            gradient: Gradient {
                GradientStop { position: 0; color: "#7cc4ff" }
                GradientStop { position: 1; color: "#2a6fb8" }
            }
            Text {
                anchors.centerIn: parent
                text: "J"
                color: "#06121d"
                font.family: Theme.fontFamily
                font.pixelSize: 13
                font.weight: Font.Bold
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.s1

            // Três pontos enquanto o motor ainda não mandou o primeiro trecho.
            Row {
                visible: item.waiting
                spacing: 5
                Layout.topMargin: Theme.s2 + 1
                Layout.alignment: Qt.AlignLeft
                Accessible.name: "Jarbas está pensando"
                Repeater {
                    model: 3
                    Rectangle {
                        required property int index
                        width: 7
                        height: 7
                        radius: 3.5
                        color: Theme.textMuted
                        SequentialAnimation on opacity {
                            running: item.waiting
                            loops: Animation.Infinite
                            PauseAnimation { duration: index * 150 }
                            NumberAnimation { from: 0.25; to: 1; duration: 350 }
                            NumberAnimation { from: 1; to: 0.25; duration: 350 }
                            PauseAnimation { duration: (2 - index) * 150 }
                        }
                    }
                }
            }

            TextEdit {
                visible: !item.waiting
                Layout.fillWidth: true
                Layout.topMargin: 3
                readOnly: true
                selectByMouse: true
                wrapMode: TextEdit.Wrap
                textFormat: TextEdit.MarkdownText
                text: item.fromUser ? "" : item.modelData.content
                color: Theme.text
                selectionColor: Theme.accent
                selectedTextColor: Theme.accentText
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontMd + 1
                onLinkActivated: function (link) { Qt.openUrlExternally(link) }
            }

            // Ações da resposta: aparecem ao passar o mouse (sempre visíveis no foco do teclado).
            Row {
                spacing: Theme.s1
                Layout.topMargin: 2
                opacity: hover.hovered || copyButton.activeFocus ? 1 : 0
                visible: !item.waiting && !item.streaming
                Behavior on opacity { NumberAnimation { duration: Theme.durFast } }

                IconButton {
                    id: copyButton
                    objectName: "copyMessage"
                    property bool copied: false
                    size: 28
                    iconName: copied ? "check" : "copy"
                    iconColor: copied ? Theme.success : Theme.textMuted
                    text: copied ? "Copiado" : "Copiar resposta"
                    onClicked: {
                        chat.copyText(item.modelData.content)
                        copied = true
                        copiedTimer.restart()
                    }
                    Timer {
                        id: copiedTimer
                        interval: 1500
                        onTriggered: copyButton.copied = false
                    }
                }
            }
        }
    }
}
