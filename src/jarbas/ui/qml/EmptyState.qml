import QtQuick
import QtQuick.Layouts

// Começo da conversa: saudação e sugestões. A sugestão só preenche a caixa de mensagem,
// para o usuário revisar antes de enviar.
ColumnLayout {
    id: empty

    signal suggestionPicked(string text)

    readonly property string greeting: {
        var hour = new Date().getHours()
        if (hour < 5) return "Boa noite"
        if (hour < 12) return "Bom dia"
        if (hour < 18) return "Boa tarde"
        return "Boa noite"
    }
    readonly property var suggestions: [
        { icon: "chat", text: "Que horas são?" },
        { icon: "grid", text: "Abra o pomodoro" },
        { icon: "bolt", text: "Me ajude a criar uma automação para o relatório semanal" },
        { icon: "list", text: "Resuma os arquivos .md da minha pasta de notas" }
    ]

    spacing: Theme.s4

    Text {
        Layout.alignment: Qt.AlignHCenter
        text: empty.greeting + ". Como posso ajudar?"
        color: Theme.text
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontHero
        font.weight: Font.Normal
        Accessible.role: Accessible.Heading
    }

    GridLayout {
        Layout.alignment: Qt.AlignHCenter
        Layout.fillWidth: true
        Layout.maximumWidth: 640
        columns: width > 520 ? 2 : 1
        columnSpacing: Theme.s2
        rowSpacing: Theme.s2

        Repeater {
            model: empty.suggestions
            delegate: Rectangle {
                id: chip
                required property var modelData
                Layout.fillWidth: true
                implicitHeight: 52
                radius: Theme.rLg
                color: tap.pressed ? Theme.surfacePressed
                       : hover.hovered ? Theme.surfaceRaised : Theme.surface
                border.width: chip.activeFocus ? 2 : 1
                border.color: chip.activeFocus ? Theme.accent : Theme.border
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: chip.modelData.text
                Keys.onReturnPressed: empty.suggestionPicked(chip.modelData.text)
                Keys.onSpacePressed: empty.suggestionPicked(chip.modelData.text)

                HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
                TapHandler { id: tap; onTapped: empty.suggestionPicked(chip.modelData.text) }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: Theme.s4
                    anchors.rightMargin: Theme.s4
                    spacing: Theme.s3
                    Icon { name: chip.modelData.icon; size: 16; color: Theme.textMuted }
                    Text {
                        Layout.fillWidth: true
                        text: chip.modelData.text
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSm + 1
                        elide: Text.ElideRight
                        maximumLineCount: 2
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }
    }
}
