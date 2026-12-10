import QtQuick
import QtQuick.Controls.Basic
import ".."

// Calculadora: Enter envia a expressão ao widget; o resultado ou o erro voltam pela ponte.
Column {
    id: calc
    required property var view
    anchors.fill: parent
    spacing: Theme.s2

    FieldLabel { width: parent.width; text: "Expressão"; help: "Pressione Enter para calcular." }
    AppTextField {
        id: input
        objectName: "calcInput"
        width: parent.width
        placeholderText: "ex.: 2+3*4"
        font.family: Theme.monoFamily
        Component.onCompleted: text = calc.view.draft
        onTextEdited: calc.view.setDraft(text)
        onAccepted: calc.view.submit(text)
    }
    Text {
        objectName: "calcResult"
        width: parent.width
        horizontalAlignment: Text.AlignRight
        text: calc.view.resultText
        color: Theme.text
        font.family: Theme.monoFamily
        font.pixelSize: 24
        elide: Text.ElideLeft
    }
    Text {
        objectName: "calcError"
        visible: calc.view.errorText.length > 0
        width: parent.width
        text: calc.view.errorText
        color: Theme.danger
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSm
        wrapMode: Text.WordWrap
    }
    Text {
        objectName: "calcHistory"
        width: parent.width
        text: calc.view.historyText
        color: Theme.textMuted
        font.family: Theme.monoFamily
        font.pixelSize: Theme.fontSm
        wrapMode: Text.WordWrap
    }
}
