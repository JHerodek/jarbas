import QtQuick
import QtQuick.Controls.Basic
import ".."

// Editor Markdown: abre e salva só pela ponte (pastas permitidas são checadas no Python).
// O texto do TextArea não fica ligado à ponte a cada tecla, para não perder o cursor.
Column {
    id: editor
    required property var view
    anchors.fill: parent
    spacing: Theme.s2

    Row {
        id: toolbar
        spacing: Theme.s1 + 2
        width: parent.width
        AppTextField {
            id: pathField
            objectName: "editorPath"
            width: parent.width - openButton.width - saveButton.width - Theme.s1 * 4
            placeholderText: "Caminho do arquivo .md"
        }
        AppButton {
            id: openButton
            objectName: "editorOpen"
            text: "Abrir"
            onClicked: {
                editor.view.openFile(pathField.text)
                body.text = editor.view.text
            }
        }
        AppButton {
            id: saveButton
            objectName: "editorSave"
            text: "Salvar"
            variant: "primary"
            onClicked: editor.view.save(false)
        }
    }
    Text {
        objectName: "editorError"
        visible: editor.view.errorText.length > 0
        width: parent.width
        text: editor.view.errorText
        color: Theme.danger
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSm
        wrapMode: Text.WordWrap
    }
    AppButton {
        objectName: "editorConfirm"
        visible: editor.view.needsConfirm
        text: "Sobrescrever o arquivo"
        variant: "danger"
        compact: true
        onClicked: editor.view.save(true)
    }
    Row {
        spacing: Theme.s2
        width: parent.width
        height: editor.height - toolbar.height - Theme.s2
                - (editor.view.errorText.length > 0 ? 24 : 0) - (editor.view.needsConfirm ? 36 : 0)
        TextArea {
            id: body
            objectName: "editorText"
            width: (parent.width - Theme.s2) / 2
            height: parent.height
            wrapMode: TextArea.Wrap
            color: Theme.text
            font.family: Theme.monoFamily
            font.pixelSize: Theme.fontSm
            selectionColor: Theme.accent
            background: Rectangle { radius: Theme.rMd; color: Theme.bg; border.color: body.activeFocus ? Theme.accent : Theme.border }
            Component.onCompleted: text = editor.view.text
            onTextEdited: editor.view.edit(text)
        }
        Text {
            objectName: "editorPreview"
            width: (parent.width - Theme.s2) / 2
            height: parent.height
            textFormat: Text.RichText
            text: editor.view.preview
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSm + 1
            wrapMode: Text.WordWrap
            clip: true
        }
    }
}
