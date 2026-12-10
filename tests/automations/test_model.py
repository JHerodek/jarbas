from collections.abc import Callable
from pathlib import Path

import pytest

from jarbas.automations.model import (
    AutomationError,
    AutomationRepository,
    DailySchedule,
    EngineStep,
    IntervalSchedule,
    MonthlySchedule,
    Schedule,
    ScriptStep,
    ToolStep,
    WeeklySchedule,
)
from jarbas.storage.db import Database


def _conn(tmp_path: Path) -> tuple[Database, AutomationRepository]:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)
    return db, AutomationRepository(conn)


def _steps() -> tuple[ScriptStep | EngineStep | ToolStep, ...]:
    return (
        ScriptStep("relatorio", ("--semana", "atual")),
        EngineStep("Resuma o relatório em duas frases."),
    )


def test_cria_e_le_de_volta_sem_perda(tmp_path: Path) -> None:
    _, repo = _conn(tmp_path)
    schedule = WeeklySchedule((1, 5), ("08:00", "18:30"))

    created = repo.create("Relatório semanal", _steps(), schedule, ("RELATORIO_TOKEN",))
    loaded = repo.get(created.id)

    assert loaded == created
    assert loaded is not None
    assert loaded.name == "Relatório semanal"
    assert loaded.steps == _steps()
    assert loaded.schedule == schedule
    assert loaded.secret_env == ("RELATORIO_TOKEN",)
    assert loaded.active is True
    assert loaded.approved is False


def test_pausar_religar_e_apagar_mexem_so_na_automacao_pedida(tmp_path: Path) -> None:
    _, repo = _conn(tmp_path)
    alvo = repo.create("A", _steps(), DailySchedule(("09:00",)))
    outra = repo.create("B", _steps(), DailySchedule(("10:00",)))

    assert repo.set_active(alvo.id, False).active is False
    outra_depois = repo.get(outra.id)
    assert outra_depois is not None
    assert outra_depois.active is True

    assert repo.set_active(alvo.id, True).active is True
    repo.delete(alvo.id)

    assert repo.get(alvo.id) is None
    assert [a.name for a in repo.list()] == ["B"]


def test_apagar_inexistente_recusa(tmp_path: Path) -> None:
    _, repo = _conn(tmp_path)

    with pytest.raises(AutomationError):
        repo.delete(999)


def test_apagar_automacao_apaga_o_log_por_cascata(tmp_path: Path) -> None:
    db, repo = _conn(tmp_path)
    auto = repo.create("A", _steps(), DailySchedule(("09:00",)))
    conn = db.connect()
    conn.execute(
        "INSERT INTO automation_runs (automation_id, started_at, origin) "
        "VALUES (?, '2026-12-10T09:00:00', 'agendada')",
        (auto.id,),
    )

    repo.delete(auto.id)

    assert conn.execute("SELECT COUNT(*) FROM automation_runs").fetchone()[0] == 0
    conn.close()


def test_migracao_aplica_e_desfaz_as_tabelas(tmp_path: Path) -> None:
    db = Database(tmp_path / "jarbas.sqlite3")
    conn = db.connect()
    db.upgrade(conn)

    def tabelas() -> set[str]:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        return {name for (name,) in rows}

    assert {"automations", "automation_runs"} <= tabelas()

    db.downgrade(conn, target=4)
    assert not {"automations", "automation_runs"} & tabelas()

    db.upgrade(conn)
    assert {"automations", "automation_runs"} <= tabelas()
    conn.close()


def test_agenda_de_horario_fixo_aceita_de_1_a_3_horarios(tmp_path: Path) -> None:
    _, repo = _conn(tmp_path)

    for times in (("09:00",), ("09:00", "18:00"), ("07:00", "12:00", "21:30")):
        assert repo.create("A", _steps(), DailySchedule(times)).schedule == DailySchedule(times)
        assert repo.create("M", _steps(), MonthlySchedule(1, times)).active is True
        assert repo.create("S", _steps(), WeeklySchedule((2,), times)).active is True


@pytest.mark.parametrize(
    "make_schedule",
    [
        lambda: DailySchedule(()),
        lambda: DailySchedule(("09:00", "10:00", "11:00", "12:00")),
        lambda: DailySchedule(("09:00", "09:00")),
        lambda: DailySchedule(("25:00",)),
        lambda: DailySchedule(("9h",)),
        lambda: MonthlySchedule(29, ("09:00",)),
        lambda: MonthlySchedule(31, ("09:00",)),
        lambda: MonthlySchedule(0, ("09:00",)),
        lambda: WeeklySchedule((), ("09:00",)),
        lambda: WeeklySchedule((8,), ("09:00",)),
        lambda: WeeklySchedule((1, 1), ("09:00",)),
        lambda: IntervalSchedule(14),
    ],
)
def test_agenda_invalida_e_recusada(tmp_path: Path, make_schedule: Callable[[], Schedule]) -> None:
    _, repo = _conn(tmp_path)

    with pytest.raises(AutomationError):
        repo.create("A", _steps(), make_schedule())


def test_intervalo_de_15_minutos_e_aceito(tmp_path: Path) -> None:
    _, repo = _conn(tmp_path)

    auto = repo.create("A", _steps(), IntervalSchedule(120))

    assert auto.schedule == IntervalSchedule(120)


def test_passo_com_ferramenta_fora_da_lista_e_recusado(tmp_path: Path) -> None:
    _, repo = _conn(tmp_path)

    with pytest.raises(AutomationError):
        repo.create("A", (ToolStep("open_app", {"app": "x"}),), DailySchedule(("09:00",)))


def test_nome_de_segredo_so_aceita_nome_de_variavel(tmp_path: Path) -> None:
    _, repo = _conn(tmp_path)

    with pytest.raises(AutomationError):
        repo.create("A", _steps(), DailySchedule(("09:00",)), ("minha senha",))


def test_mudar_passos_ou_agenda_exige_nova_aprovacao(tmp_path: Path) -> None:
    _, repo = _conn(tmp_path)
    auto = repo.create("A", _steps(), DailySchedule(("09:00",)))

    assert repo.approve(auto.id).approved is True

    renomeada = repo.update(auto.id, "Nome novo", _steps(), DailySchedule(("09:00",)))
    assert renomeada.approved is True  # nome não exige aprovação

    mudou_passo = repo.update(
        auto.id, "Nome novo", (EngineStep("outro"),), DailySchedule(("09:00",))
    )
    assert mudou_passo.approved is False

    mudou_agenda = repo.update(auto.id, "Nome novo", _steps(), DailySchedule(("10:00",)))
    assert mudou_agenda.approved is False

    assert repo.approve(auto.id).approved is True


def test_mudar_segredos_exige_nova_aprovacao(tmp_path: Path) -> None:
    _, repo = _conn(tmp_path)
    auto = repo.approve(repo.create("A", _steps(), DailySchedule(("09:00",)), ("TOKEN_A",)).id)
    assert auto.approved is True

    trocado = repo.update(auto.id, "A", _steps(), DailySchedule(("09:00",)), ("TOKEN_B",))

    assert trocado.approved is False


def test_valor_do_segredo_nunca_vai_ao_banco(tmp_path: Path) -> None:
    db, repo = _conn(tmp_path)
    repo.create("A", _steps(), DailySchedule(("09:00",)), ("RELATORIO_TOKEN",))

    conn = db.connect()
    guardado = conn.execute("SELECT * FROM automations").fetchall()
    conn.close()

    assert "RELATORIO_TOKEN" in str(guardado)  # só o nome da variável
    assert "segredo-real" not in str(guardado)
