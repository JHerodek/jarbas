import QtQuick
import QtQuick.Layouts

// Aviso em faixa: info, warning ou danger. Some quando o texto está vazio. Com `dismissible`,
// mostra o botão de fechar e emite `dismissed`.
Rectangle {
    id: banner

    property string text: ""
    property string kind: "warning"
    property bool dismissible: false
    signal dismissed()

    readonly property color tone: kind === "danger" ? Theme.danger
                                  : kind === "info" ? Theme.accent : Theme.warning

    visible: text.length > 0
    implicitHeight: row.implicitHeight + Theme.s2 * 2
    radius: Theme.rMd
    color: kind === "danger" ? Theme.dangerSoft : kind === "info" ? Theme.accentSoft : Theme.warningSoft
    border.color: Qt.rgba(tone.r, tone.g, tone.b, 0.35)
    Accessible.role: Accessible.AlertMessage
    Accessible.name: text

    RowLayout {
        id: row
        anchors.fill: parent
        anchors.leftMargin: Theme.s3
        anchors.rightMargin: banner.dismissible ? Theme.s1 : Theme.s3
        spacing: Theme.s2

        Icon {
            name: banner.kind === "info" ? "info" : "alert"
            color: banner.tone
            size: 16
            Layout.alignment: Qt.AlignTop
            Layout.topMargin: 1
        }
        Text {
            Layout.fillWidth: true
            text: banner.text
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSm + 1
            wrapMode: Text.WordWrap
        }
        IconButton {
            visible: banner.dismissible
            iconName: "close"
            text: "Fechar aviso"
            size: 26
            onClicked: banner.dismissed()
        }
    }
}
