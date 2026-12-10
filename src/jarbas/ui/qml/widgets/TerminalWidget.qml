import QtQuick
import QtQuick.Controls

// Terminal: a linha digitada vai ao PowerShell pela ponte; a saída é só exibida aqui.
Column {
    id: term
    required property var view
    anchors.fill: parent
    spacing: 6

    Text {
        objectName: "terminalError"
        visible: term.view.errorText.length > 0
        width: parent.width
        text: term.view.errorText
        color: "#ffb4a8"
        wrapMode: Text.WordWrap
    }
    TextArea {
        objectName: "terminalOutput"
        width: parent.width
        height: parent.height - input.height - 12
        readOnly: true
        text: term.view.output
        font.family: "Consolas"
        font.pixelSize: 12
        wrapMode: TextArea.NoWrap
    }
    TextField {
        id: input
        objectName: "terminalInput"
        width: parent.width
        placeholderText: "Digite um comando e pressione Enter"
        onAccepted: {
            term.view.send(text)
            text = ""
        }
    }
}
