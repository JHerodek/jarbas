import QtQuick
import QtQuick.Controls

// Calculadora: Enter envia a expressão ao widget; o resultado ou o erro voltam pela ponte.
Column {
    id: calc
    required property var view
    anchors.fill: parent
    spacing: 6

    Label { text: "Expressão" }
    TextField {
        id: input
        objectName: "calcInput"
        width: parent.width
        placeholderText: "Ex.: 2+3*4"
        Component.onCompleted: text = calc.view.draft
        onTextEdited: calc.view.setDraft(text)
        onAccepted: calc.view.submit(text)
    }
    Text {
        objectName: "calcResult"
        text: calc.view.resultText
        color: "#e6edf3"
        font.pixelSize: 22
    }
    Text {
        objectName: "calcError"
        visible: calc.view.errorText.length > 0
        width: parent.width
        text: calc.view.errorText
        color: "#ffb4a8"
        wrapMode: Text.WordWrap
    }
    Text {
        objectName: "calcHistory"
        width: parent.width
        text: calc.view.historyText
        color: "#9fb0c3"
        font.pixelSize: 12
        wrapMode: Text.WordWrap
    }
}
