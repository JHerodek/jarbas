import QtQuick
import QtQuick.Controls.Basic

// Botão de texto do Jarbas. Variantes: primary (ação principal), secondary, ghost e danger.
Button {
    id: control

    property string variant: "secondary"
    property string iconName: ""
    property bool compact: false

    readonly property color fillColor: {
        if (variant === "primary")
            return down ? Theme.accentPressed : hovered ? Theme.accentHover : Theme.accent
        if (variant === "danger")
            return down ? Theme.danger : hovered ? Theme.dangerHover : Theme.danger
        if (variant === "ghost")
            return down ? Theme.surfacePressed : hovered ? Theme.surfaceHover : "transparent"
        return down ? Theme.surfacePressed : hovered ? Theme.surfaceHover : Theme.surfaceRaised
    }
    readonly property color labelColor: variant === "primary" ? Theme.accentText
                                        : variant === "danger" ? "#1a0706" : Theme.text

    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    font.family: Theme.fontFamily
    font.pixelSize: compact ? Theme.fontSm : Theme.fontMd
    font.weight: Font.DemiBold
    implicitHeight: compact ? 28 : Theme.controlHeight
    leftPadding: compact ? Theme.s3 - 2 : Theme.s4
    rightPadding: compact ? Theme.s3 - 2 : Theme.s4
    opacity: enabled ? 1 : 0.45
    Accessible.name: text

    contentItem: Item {
        implicitWidth: row.implicitWidth
        implicitHeight: row.implicitHeight
        Row {
            id: row
            anchors.centerIn: parent
            spacing: Theme.s2 - 2
            Icon {
                visible: control.iconName.length > 0
                name: control.iconName
                size: control.compact ? 14 : 16
                color: control.labelColor
                anchors.verticalCenter: parent.verticalCenter
            }
            Text {
                text: control.text
                font: control.font
                color: control.labelColor
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }

    background: Rectangle {
        radius: Theme.rMd
        color: control.fillColor
        border.width: control.visualFocus ? 2 : (control.variant === "secondary" ? 1 : 0)
        border.color: control.visualFocus ? Theme.accent : Theme.border
        Behavior on color { ColorAnimation { duration: Theme.durFast } }
    }
}
