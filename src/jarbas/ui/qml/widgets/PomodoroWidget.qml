import QtQuick
import QtQuick.Controls

// Pomodoro: tempo restante, etapa atual e os quatro botões. Tudo vem de PomodoroView.
Column {
    id: pomodoro
    required property var view
    anchors.fill: parent
    spacing: 6

    Text {
        objectName: "pomodoroTime"
        text: pomodoro.view.timeText
        color: "#e6edf3"
        font.pixelSize: 40
        font.bold: true
    }
    Text {
        objectName: "pomodoroStep"
        text: pomodoro.view.stepText
        color: "#9fb0c3"
        font.pixelSize: 14
    }
    Text {
        objectName: "pomodoroCycles"
        text: pomodoro.view.cycleText
        color: "#9fb0c3"
        font.pixelSize: 12
    }
    Text {
        objectName: "pomodoroMessage"
        visible: text.length > 0
        width: parent.width
        text: pomodoro.view.message
        color: "#e6edf3"
        wrapMode: Text.WordWrap
    }
    Row {
        spacing: 6
        Button {
            objectName: "pomodoroStart"
            text: "Iniciar"
            enabled: !pomodoro.view.running && !pomodoro.view.paused
            onClicked: pomodoro.view.start()
        }
        Button {
            objectName: "pomodoroPause"
            text: "Pausar"
            enabled: pomodoro.view.running
            onClicked: pomodoro.view.pause()
        }
        Button {
            objectName: "pomodoroResume"
            text: "Retomar"
            enabled: pomodoro.view.paused
            onClicked: pomodoro.view.resume()
        }
        Button {
            objectName: "pomodoroReset"
            text: "Reiniciar"
            onClicked: pomodoro.view.reset()
        }
    }
}
