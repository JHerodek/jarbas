import QtQuick
import QtQuick.Controls.Basic
import ".."

// Terminal: a linha digitada vai ao PowerShell pela ponte; a saída é só exibida aqui.
Column {
    id: term
    required property var view
    anchors.fill: parent
    spacing: Theme.s2

    Text {
        objectName: "terminalError"
        visible: term.view.errorText.length > 0
        width: parent.width
        text: term.view.errorText
        color: Theme.danger
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSm
        wrapMode: Text.WordWrap
    }
    ScrollView {
        width: parent.width
        height: parent.height - input.height - Theme.s2 - (term.view.errorText.length > 0 ? 24 : 0)
        TextArea {
            objectName: "terminalOutput"
            readOnly: true
            text: term.view.output
            color: Theme.text
            font.family: Theme.monoFamily
            font.pixelSize: Theme.fontSm
            wrapMode: TextArea.NoWrap
            selectByMouse: true
            selectionColor: Theme.accent
            background: Rectangle { radius: Theme.rMd; color: "#0a0c0f"; border.color: Theme.border }
        }
    }
    AppTextField {
        id: input
        objectName: "terminalInput"
        width: parent.width
        font.family: Theme.monoFamily
        placeholderText: "Digite um comando e pressione Enter"
        onAccepted: {
            term.view.send(text)
            text = ""
        }
    }
}
