import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Item de navegação da barra lateral: ícone, rótulo, marcação de selecionado e um
// indicador opcional à direita (ponto ou atalho).
ItemDelegate {
    id: control

    property string iconName: ""
    property bool selected: false
    property string trailing: ""
    property bool showDot: false
    property color dotColor: Theme.danger

    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    implicitHeight: 36
    leftPadding: Theme.s3
    rightPadding: Theme.s2
    font.family: Theme.fontFamily
    font.pixelSize: Theme.fontMd
    Accessible.name: text

    contentItem: RowLayout {
        spacing: Theme.s3
        Icon {
            visible: control.iconName.length > 0
            name: control.iconName
            size: 17
            color: control.selected || control.hovered ? Theme.text : Theme.textMuted
        }
        Text {
            Layout.fillWidth: true
            text: control.text
            color: control.selected || control.hovered ? Theme.text : Theme.textMuted
            font: control.font
            elide: Text.ElideRight
        }
        Rectangle {
            visible: control.showDot
            width: 8
            height: 8
            radius: 4
            color: control.dotColor
        }
        Text {
            visible: control.trailing.length > 0 && control.hovered
            text: control.trailing
            color: Theme.textFaint
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontXs
        }
    }

    background: Rectangle {
        radius: Theme.rMd
        color: control.down ? Theme.surfacePressed
               : control.selected ? Theme.surfaceRaised
               : control.hovered ? Theme.surface : "transparent"
        border.width: control.visualFocus ? 2 : 0
        border.color: Theme.accent
    }
}
