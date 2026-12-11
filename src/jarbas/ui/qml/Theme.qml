pragma Singleton
import QtQuick

// Tokens visuais do Jarbas: cores, espaçamento (grade de 4 px), raios, tipografia e tempos de
// animação. Toda tela usa estes valores, nunca cores ou medidas soltas.
QtObject {
    // Superfícies, da mais funda à mais alta.
    readonly property color sidebar: "#0f1114"
    readonly property color bg: "#14161a"
    readonly property color surface: "#1b1e23"
    readonly property color surfaceRaised: "#22262c"
    readonly property color surfaceHover: "#2a2e35"
    readonly property color surfacePressed: "#323741"
    readonly property color border: "#2b3037"
    readonly property color borderStrong: "#3b424c"
    readonly property color overlay: "#b3080a0d"

    // Texto.
    readonly property color text: "#e8eaed"
    readonly property color textMuted: "#a0a8b3"
    readonly property color textFaint: "#6d7581"

    // Acento (o mesmo azul do rosto) e estados.
    readonly property color accent: "#4fa8f0"
    readonly property color accentHover: "#6ab7f4"
    readonly property color accentPressed: "#3b93db"
    readonly property color accentText: "#06121d"
    readonly property color accentSoft: "#14283b"
    readonly property color danger: "#ef6a63"
    readonly property color dangerHover: "#f3847e"
    readonly property color dangerSoft: "#341b1b"
    readonly property color warning: "#e8b04f"
    readonly property color warningSoft: "#30271a"
    readonly property color success: "#56c48a"
    readonly property color successSoft: "#16301f"

    // Espaçamento.
    readonly property int s1: 4
    readonly property int s2: 8
    readonly property int s3: 12
    readonly property int s4: 16
    readonly property int s5: 24
    readonly property int s6: 32
    readonly property int s7: 48

    // Raios.
    readonly property int rSm: 6
    readonly property int rMd: 8
    readonly property int rLg: 12
    readonly property int rXl: 20

    // Tipografia: Segoe UI no Windows (sistema-alvo); fonte do sistema nos demais.
    readonly property string fontFamily: Qt.platform.os === "windows" ? "Segoe UI" : "Inter"
    readonly property string monoFamily: Qt.platform.os === "windows" ? "Consolas" : "DejaVu Sans Mono"
    readonly property int fontXs: 11
    readonly property int fontSm: 12
    readonly property int fontMd: 14
    readonly property int fontLg: 16
    readonly property int fontXl: 20
    readonly property int fontHero: 26

    // Medidas de controle.
    readonly property int controlHeight: 34
    readonly property int iconButton: 32
    readonly property int sidebarWidth: 264
    readonly property int contentMaxWidth: 760

    // Animação: curtas e só de opacidade, posição e tamanho.
    readonly property int durFast: 120
    readonly property int durMed: 200

    // Nome de cada modo de motor na tela (a chave vai ao controlador).
    function engineName(mode) {
        switch (mode) {
        case "auto": return "Automático"
        case "claude": return "Claude"
        case "gemini": return "Gemini"
        case "gemma": return "IA local"
        }
        return mode
    }

    // `autoHint` vem do controlador: a ordem do automático depende do interruptor do Claude.
    function engineHint(mode, autoHint) {
        switch (mode) {
        case "auto": return autoHint
        case "claude": return "Só o Claude"
        case "gemini": return "Só o Gemini (API gratuita)"
        case "gemma": return "Só a IA local, offline, pelo Foundry Local"
        }
        return ""
    }
}
