from typing import Any

from jarbas.ui.settings import SettingsController


def _controller(saved: list[tuple[str, str]], key_saved: bool = False) -> SettingsController:
    return SettingsController(
        gemini_model="",
        key_saved=key_saved,
        claude_auth="login do Claude Code (assinatura)",
        on_save=lambda model, key: saved.append((model, key)),
    )


def test_modelo_comeca_vazio_e_chave_nao_aparece_na_tela(qapp: Any) -> None:
    controller = _controller([])

    assert controller.geminiModel == ""
    assert controller.geminiKeySaved is False
    assert not hasattr(controller, "geminiKey")


def test_salvar_envia_modelo_e_chave_ao_gravador(qapp: Any) -> None:
    saved: list[tuple[str, str]] = []
    controller = _controller(saved)

    controller.save("  gemini-x  ", " segredo ")

    assert saved == [("gemini-x", "segredo")]
    assert controller.geminiModel == "gemini-x"
    assert controller.geminiKeySaved is True


def test_campo_de_chave_vazio_mantem_a_atual(qapp: Any) -> None:
    saved: list[tuple[str, str]] = []
    controller = _controller(saved, key_saved=True)

    controller.save("gemini-x", "")

    assert saved == [("gemini-x", "")]
    assert controller.geminiKeySaved is True


def test_claude_mostra_como_esta_autenticado(qapp: Any) -> None:
    controller = _controller([])

    assert controller.claudeAuth == "login do Claude Code (assinatura)"
