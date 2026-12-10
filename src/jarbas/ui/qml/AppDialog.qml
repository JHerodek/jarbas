import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Janela de diálogo padrão: título, subtítulo, corpo com rolagem e linha de ações à direita.
// Esc e o botão de fechar cancelam; nada muda até o usuário escolher uma ação.
Popup {
    id: dialog

    property string title: ""
    property string subtitle: ""
    property int dialogWidth: 520
    default property alias content: body.data
    property alias actions: actionRow.data

    parent: Overlay.overlay
    anchors.centerIn: Overlay.overlay
    modal: true
    focus: true
    padding: 0
    width: Math.min(dialogWidth, (parent ? parent.width : dialogWidth) - Theme.s6)
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

    Overlay.modal: Rectangle { color: Theme.overlay }

    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.durMed; easing.type: Easing.OutCubic }
        NumberAnimation { property: "scale"; from: 0.97; to: 1; duration: Theme.durMed; easing.type: Easing.OutCubic }
    }
    exit: Transition {
        NumberAnimation { property: "opacity"; from: 1; to: 0; duration: Theme.durFast }
    }

    background: Rectangle {
        radius: Theme.rLg
        color: Theme.surface
        border.color: Theme.border
    }

    contentItem: ColumnLayout {
        spacing: 0

        RowLayout {
            Layout.fillWidth: true
            Layout.margins: Theme.s5
            Layout.bottomMargin: Theme.s4
            spacing: Theme.s3

            ColumnLayout {
                Layout.fillWidth: true
                spacing: Theme.s1
                Text {
                    Layout.fillWidth: true
                    text: dialog.title
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontLg + 1
                    font.weight: Font.DemiBold
                    wrapMode: Text.WordWrap
                    Accessible.role: Accessible.Heading
                }
                Text {
                    visible: dialog.subtitle.length > 0
                    Layout.fillWidth: true
                    text: dialog.subtitle
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSm + 1
                    wrapMode: Text.WordWrap
                }
            }
            IconButton {
                Layout.alignment: Qt.AlignTop
                iconName: "close"
                text: "Fechar"
                shortcut: "Esc"
                onClicked: dialog.close()
            }
        }

        ScrollView {
            id: scroll
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(body.implicitHeight,
                                             (dialog.parent ? dialog.parent.height : 720) - 220)
            contentWidth: availableWidth
            clip: true

            ColumnLayout {
                id: body
                width: scroll.availableWidth - Theme.s5 * 2
                x: Theme.s5
                spacing: Theme.s3
            }
        }

        Rectangle {
            visible: actionRow.children.length > 0
            Layout.fillWidth: true
            Layout.topMargin: Theme.s4
            implicitHeight: 1
            color: Theme.border
        }

        RowLayout {
            visible: actionRow.children.length > 0
            Layout.fillWidth: true
            Layout.margins: Theme.s4
            Layout.leftMargin: Theme.s5
            Layout.rightMargin: Theme.s5
            Item { Layout.fillWidth: true }
            Row {
                id: actionRow
                spacing: Theme.s2
            }
        }

        Item { visible: actionRow.children.length === 0; implicitHeight: Theme.s5 }
    }
}
