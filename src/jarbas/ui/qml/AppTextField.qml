import QtQuick
import QtQuick.Controls.Basic

// Campo de texto do Jarbas: borda que destaca no foco. O rótulo fica fora (FieldLabel):
// o texto de exemplo só mostra o formato esperado.
TextField {
    id: control
    font.family: Theme.fontFamily
    font.pixelSize: Theme.fontMd
    color: Theme.text
    placeholderTextColor: Theme.textFaint
    selectionColor: Theme.accent
    selectedTextColor: Theme.accentText
    implicitHeight: Theme.controlHeight + 2
    leftPadding: Theme.s3
    rightPadding: Theme.s3
    hoverEnabled: true

    background: Rectangle {
        radius: Theme.rMd
        color: Theme.bg
        border.width: control.activeFocus ? 2 : 1
        border.color: control.activeFocus ? Theme.accent
                      : control.hovered ? Theme.borderStrong : Theme.border
    }
}
