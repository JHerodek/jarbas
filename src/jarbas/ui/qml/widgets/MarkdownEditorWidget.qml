import QtQuick
import QtQuick.Controls

// Editor Markdown: abre e salva só pela ponte (pastas permitidas são checadas no Python).
// O texto do TextArea não fica ligado à ponte a cada tecla, para não perder o cursor.
Column {
    id: editor
    required property var view
    anchors.fill: parent
    spacing: 6

    Row {
        spacing: 6
        width: parent.width
        TextField {
            id: pathField
            objectName: "editorPath"
            width: parent.width - 170
            placeholderText: "Caminho do arquivo .md"
        }
        Button {
            objectName: "editorOpen"
            text: "Abrir"
            onClicked: {
                editor.view.openFile(pathField.text)
                body.text = editor.view.text
            }
        }
        Button {
            objectName: "editorSave"
            text: "Salvar"
            onClicked: editor.view.save(false)
        }
    }
    Text {
        objectName: "editorError"
        visible: editor.view.errorText.length > 0
        width: parent.width
        text: editor.view.errorText
        color: "#ffb4a8"
        wrapMode: Text.WordWrap
    }
    Button {
        objectName: "editorConfirm"
        visible: editor.view.needsConfirm
        text: "Sobrescrever"
        onClicked: editor.view.save(true)
    }
    Row {
        spacing: 6
        width: parent.width
        height: editor.height - 110
        TextArea {
            id: body
            objectName: "editorText"
            width: (parent.width - 6) / 2
            height: parent.height
            wrapMode: TextArea.Wrap
            Component.onCompleted: text = editor.view.text
            onTextEdited: editor.view.edit(text)
        }
        Text {
            objectName: "editorPreview"
            width: (parent.width - 6) / 2
            height: parent.height
            textFormat: Text.RichText
            text: editor.view.preview
            color: "#e6edf3"
            wrapMode: Text.WordWrap
        }
    }
}
