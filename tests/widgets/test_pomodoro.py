import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from jarbas.storage.db import Database, discover_migrations
from jarbas.storage.pomodoro_steps import PomodoroStepRepository
from jarbas.voice.tts import SpeechError
from jarbas.widgets.pomodoro import (
    FOCUS,
    LONG_BREAK,
    SHORT_BREAK,
    PomodoroSettings,
    PomodoroWidget,
)

START = datetime(2026, 12, 10, 15, 0, 0, tzinfo=UTC)


class SimulatedClock:
    def __init__(self) -> None:
        self.moment = START

    def __call__(self) -> datetime:
        return self.moment

    def advance(self, seconds: float) -> None:
        self.moment = self.moment + timedelta(seconds=seconds)


class SpeechSpy:
    def __init__(self, fail: bool = False) -> None:
        self.phrases: list[str] = []
        self._fail = fail

    def __call__(self, phrase: str) -> None:
        if self._fail:
            raise SpeechError("sem voz")
        self.phrases.append(phrase)


def _database(path: Path) -> sqlite3.Connection:
    db = Database(path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    return conn


def _widget(conn: sqlite3.Connection, clock: SimulatedClock, speech: SpeechSpy) -> PomodoroWidget:
    return PomodoroWidget(PomodoroStepRepository(conn), speech, clock)


def _run_full_cycle(widget: PomodoroWidget, clock: SimulatedClock) -> None:
    """Anda o relógio pelas 8 etapas de um ciclo (4 focos, 3 pausas curtas, 1 longa)."""
    widget.start()
    for _ in range(8):
        clock.advance(widget.remaining_seconds())
        widget.tick()


def test_ciclo_completo_fica_no_historico_na_ordem_certa(tmp_path: Path) -> None:
    conn = _database(tmp_path)
    clock = SimulatedClock()
    widget = _widget(conn, clock, SpeechSpy())

    _run_full_cycle(widget, clock)

    registros = PomodoroStepRepository(conn).list()
    assert [r.kind for r in registros] == [
        FOCUS,
        SHORT_BREAK,
        FOCUS,
        SHORT_BREAK,
        FOCUS,
        SHORT_BREAK,
        FOCUS,
        LONG_BREAK,
    ]
    assert [r.duration_seconds for r in registros] == [25 * 60, 5 * 60] * 3 + [25 * 60, 15 * 60]
    assert widget.cycle_count == 1
    conn.close()


def test_cada_etapa_gera_uma_fala(tmp_path: Path) -> None:
    conn = _database(tmp_path)
    clock = SimulatedClock()
    speech = SpeechSpy()
    widget = _widget(conn, clock, speech)

    _run_full_cycle(widget, clock)

    assert len(speech.phrases) == 8
    assert speech.phrases[0] == "Foco concluído. Hora de uma pausa curta."
    assert speech.phrases[1] == "Pausa encerrada. Vamos ao foco."
    assert speech.phrases[-2] == "Foco concluído. Hora de uma pausa longa."
    assert speech.phrases[-1] == "Pausa longa encerrada. Vamos começar outro ciclo."
    conn.close()


def test_sem_voz_o_aviso_fica_so_na_tela(tmp_path: Path) -> None:
    conn = _database(tmp_path)
    clock = SimulatedClock()
    widget = _widget(conn, clock, SpeechSpy(fail=True))

    widget.start()
    clock.advance(25 * 60)
    widget.tick()

    assert widget.message == "Foco concluído. Hora de uma pausa curta."
    assert [r.kind for r in PomodoroStepRepository(conn).list()] == [FOCUS]
    conn.close()


def test_reiniciar_zera_o_ciclo_e_mantem_o_historico(tmp_path: Path) -> None:
    conn = _database(tmp_path)
    clock = SimulatedClock()
    widget = _widget(conn, clock, SpeechSpy())
    widget.start()
    clock.advance(25 * 60)
    widget.tick()
    assert widget.current_kind == SHORT_BREAK

    widget.reset()

    assert widget.current_kind == FOCUS
    assert not widget.running
    assert len(PomodoroStepRepository(conn).list()) == 1
    conn.close()


def test_pausar_e_retomar_nao_perde_tempo(tmp_path: Path) -> None:
    conn = _database(tmp_path)
    clock = SimulatedClock()
    widget = _widget(conn, clock, SpeechSpy())
    widget.start()
    clock.advance(600)
    widget.pause()
    clock.advance(3600)  # pausado: o tempo não conta
    widget.resume()
    clock.advance(25 * 60 - 600)
    widget.tick()

    assert PomodoroStepRepository(conn).list()[0].kind == FOCUS
    conn.close()


def test_fechar_para_e_nao_continua_em_segundo_plano(tmp_path: Path) -> None:
    conn = _database(tmp_path)
    clock = SimulatedClock()
    widget = _widget(conn, clock, SpeechSpy())
    widget.start()

    widget.close()
    clock.advance(60 * 60)
    widget.tick()

    assert not widget.running
    assert PomodoroStepRepository(conn).list() == []
    conn.close()


def test_duracoes_podem_ser_configuradas(tmp_path: Path) -> None:
    conn = _database(tmp_path)
    clock = SimulatedClock()
    settings = PomodoroSettings(focus_minutes=1, short_break_minutes=1, focus_before_long_break=1)
    widget = PomodoroWidget(
        PomodoroStepRepository(conn),
        SpeechSpy(),
        clock,
        settings,
    )

    widget.start()
    clock.advance(60)
    widget.tick()

    assert widget.current_kind == LONG_BREAK
    assert widget.duration_seconds() == 15 * 60
    conn.close()


def test_migracao_4_cria_e_remove_historico(tmp_path: Path) -> None:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)

    assert db.downgrade(conn, target=3) == 3
    tabelas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "pomodoro_steps" not in tabelas
    assert db.upgrade(conn) == discover_migrations()[-1].version
    assert PomodoroStepRepository(conn).list() == []
    conn.close()


def test_texto_invalido_nos_campos_e_recusado() -> None:
    from jarbas.widgets.pomodoro import PomodoroError, parse_settings

    for campos in [
        ("0", "5", "15", "4"),
        ("-1", "5", "15", "4"),
        ("dez", "5", "15", "4"),
        ("", "5", "15", "4"),
        ("25", "5", "15", "0"),
    ]:
        with pytest.raises(PomodoroError):
            parse_settings(*campos)


def test_campos_validos_viram_ajustes() -> None:
    from jarbas.widgets.pomodoro import parse_settings

    assert parse_settings(" 10 ", "5", "20", "3") == PomodoroSettings(10, 5, 20, 3)


def test_mudar_tempos_com_o_relogio_andando_e_recusado(tmp_path: Path) -> None:
    from jarbas.widgets.pomodoro import PomodoroError

    conn = _database(tmp_path)
    clock = SimulatedClock()
    widget = _widget(conn, clock, SpeechSpy())
    widget.start()

    with pytest.raises(PomodoroError, match="Pare o pomodoro"):
        widget.set_settings(PomodoroSettings(focus_minutes=10))
    assert widget.settings == PomodoroSettings()
    conn.close()


def test_mudar_tempos_parado_zera_o_ciclo_e_mantem_o_historico(tmp_path: Path) -> None:
    conn = _database(tmp_path)
    clock = SimulatedClock()
    widget = _widget(conn, clock, SpeechSpy())
    _run_full_cycle(widget, clock)
    widget.pause()

    widget.set_settings(PomodoroSettings(focus_minutes=10))

    assert widget.settings.focus_minutes == 10
    assert widget.duration_seconds() == 10 * 60
    assert widget.current_kind == FOCUS
    assert PomodoroStepRepository(conn).list()  # histórico continua gravado
    conn.close()


def test_pomodoro_usa_os_tempos_gravados_no_config(tmp_path: Path) -> None:
    from jarbas.config import ConfigStore

    store = ConfigStore(tmp_path / "dados")
    config = store.load()
    config.pomodoro_focus_minutes = 2
    config.pomodoro_short_break_minutes = 1
    config.pomodoro_long_break_minutes = 3
    config.pomodoro_focus_before_long_break = 2
    store.save(config)

    recarregada = ConfigStore(tmp_path / "dados").load()
    ajuste = PomodoroSettings(
        recarregada.pomodoro_focus_minutes,
        recarregada.pomodoro_short_break_minutes,
        recarregada.pomodoro_long_break_minutes,
        recarregada.pomodoro_focus_before_long_break,
    )
    conn = _database(tmp_path)
    clock = SimulatedClock()
    widget = PomodoroWidget(PomodoroStepRepository(conn), SpeechSpy(), clock, ajuste)

    widget.start()
    clock.advance(2 * 60)
    widget.tick()

    assert widget.current_kind == SHORT_BREAK
    assert widget.duration_seconds() == 60
    conn.close()
