import QtQuick

// Ícone vetorial de traço (grade 24 × 24), com cor ajustável. Sem arquivos de imagem:
// o caminho SVG é desenhado num Canvas, que respeita o recorte dos itens acima.
Item {
    id: icon

    property string name: ""
    property color color: Theme.text
    property real size: 18
    property real strokeWidth: 1.8

    implicitWidth: size
    implicitHeight: size

    readonly property var paths: ({
        "plus": "M12 5 L12 19 M5 12 L19 12",
        "close": "M6 6 L18 18 M18 6 L6 18",
        "send": "M12 19 L12 5 M6 11 L12 5 L18 11",
        "stop": "M7.5 7.5 L16.5 7.5 L16.5 16.5 L7.5 16.5 Z",
        "mic": "M12 3 A3 3 0 0 1 15 6 L15 11 A3 3 0 0 1 9 11 L9 6 A3 3 0 0 1 12 3 Z M5.5 11 A6.5 6.5 0 0 0 18.5 11 M12 17.5 L12 21",
        "copy": "M9 9 L19 9 L19 19 L9 19 Z M5 15 L5 5 L15 5",
        "check": "M5 12.5 L10 17.5 L19 7",
        "trash": "M4 7 L20 7 M9.5 7 L9.5 4 L14.5 4 L14.5 7 M6.5 7 L7.5 20 L16.5 20 L17.5 7 M10.5 11 L10.5 16 M13.5 11 L13.5 16",
        "sidebar": "M4 5 L20 5 L20 19 L4 19 Z M9.5 5 L9.5 19",
        "chat": "M4 5 L20 5 L20 16 L10 16 L6 20 L6 16 L4 16 Z",
        "bolt": "M13 3 L5.5 13.5 L11.5 13.5 L10.5 21 L18.5 10.5 L12.5 10.5 Z",
        "grid": "M4.5 4.5 L10 4.5 L10 10 L4.5 10 Z M14 4.5 L19.5 4.5 L19.5 10 L14 10 Z M4.5 14 L10 14 L10 19.5 L4.5 19.5 Z M14 14 L19.5 14 L19.5 19.5 L14 19.5 Z",
        "eye": "M2.5 12 C5.5 6.5 18.5 6.5 21.5 12 C18.5 17.5 5.5 17.5 2.5 12 Z M12 9 A3 3 0 1 1 11.99 9 Z",
        "sliders": "M4 7 L13 7 M17 7 L20 7 M15 5 L15 9 M4 17 L7 17 M11 17 L20 17 M9 15 L9 19",
        "chevron": "M7 10 L12 15 L17 10",
        "alert": "M12 4 L21 19.5 L3 19.5 Z M12 10 L12 14 M12 16.8 L12 17.2",
        "info": "M12 3.5 A8.5 8.5 0 1 1 11.99 3.5 Z M12 11 L12 16 M12 7.8 L12 8.2",
        "shield": "M12 3 L19.5 6 L19.5 11.5 C19.5 16 16 19.5 12 21 C8 19.5 4.5 16 4.5 11.5 L4.5 6 Z M9 12 L11 14 L15 10",
        "play": "M8 5.5 L18 12 L8 18.5 Z",
        "pause": "M8 6 L8 18 M16 6 L16 18",
        "list": "M9 6 L20 6 M9 12 L20 12 M9 18 L20 18 M4.5 6 L4.6 6 M4.5 12 L4.6 12 M4.5 18 L4.6 18",
        "arrowDown": "M12 5 L12 19 M6 13 L12 19 L18 13"
    })
    readonly property bool filled: name === "stop" || name === "play"

    onNameChanged: canvas.requestPaint()
    onColorChanged: canvas.requestPaint()
    onSizeChanged: canvas.requestPaint()
    onStrokeWidthChanged: canvas.requestPaint()

    Canvas {
        id: canvas
        anchors.fill: parent
        antialiasing: true
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var data = icon.paths[icon.name]
            if (!data) return
            ctx.scale(width / 24, height / 24)
            ctx.lineWidth = icon.strokeWidth
            ctx.lineCap = "round"
            ctx.lineJoin = "round"
            ctx.strokeStyle = icon.color
            ctx.fillStyle = icon.color
            ctx.path = data
            if (icon.filled) ctx.fill()
            ctx.stroke()
        }
    }
}
