import QtQuick
import QtQuick.Layouts

// Rótulo visível de um campo, com uma linha de ajuda opcional abaixo.
ColumnLayout {
    id: field
    property string text: ""
    property string help: ""
    spacing: 2
    Layout.fillWidth: true

    Text {
        text: field.text
        color: Theme.text
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSm
        font.weight: Font.DemiBold
    }
    Text {
        visible: field.help.length > 0
        Layout.fillWidth: true
        text: field.help
        color: Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontXs
        wrapMode: Text.WordWrap
    }
}
