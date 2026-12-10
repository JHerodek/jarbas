import QtQuick
import QtQuick.Controls.Basic

// Botão quadrado só com ícone. `text` é o nome acessível e aparece na dica ao passar o mouse;
// `shortcut` (opcional) aparece na dica ao lado do nome.
Button {
    id: control

    property string iconName: ""
    property string shortcut: ""
    property color iconColor: Theme.textMuted
    property bool active: false
    property int size: Theme.iconButton

    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    implicitWidth: size
    implicitHeight: size
    padding: 0
    opacity: enabled ? 1 : 0.4
    Accessible.name: text

    ToolTip.visible: hovered && text.length > 0
    ToolTip.delay: 500
    ToolTip.text: shortcut.length > 0 ? text + "  ·  " + shortcut : text

    contentItem: Item {
        Icon {
            anchors.centerIn: parent
            name: control.iconName
            size: Math.round(control.size * 0.55)
            color: control.active || control.hovered ? Theme.text : control.iconColor
        }
    }

    background: Rectangle {
        radius: Theme.rMd
        color: control.down ? Theme.surfacePressed
               : control.active ? Theme.surfaceRaised
               : control.hovered ? Theme.surfaceHover : "transparent"
        border.width: control.visualFocus ? 2 : 0
        border.color: Theme.accent
        Behavior on color { ColorAnimation { duration: Theme.durFast } }
    }
}
