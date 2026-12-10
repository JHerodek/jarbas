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


def test_modelo_do_gemma_vem_da_configuracao_e_e_gravado(qapp: Any) -> None:
    saved: list[str] = []
    controller = SettingsController(
        gemini_model="",
        key_saved=False,
        claude_auth="login do Claude Code (assinatura)",
        on_save=lambda model, key: None,
        gemma_model="gemma4:e4b",
        on_save_gemma=saved.append,
    )

    assert controller.gemmaModel == "gemma4:e4b"

    controller.saveGemma("  gemma4:e2b ")

    assert saved == ["gemma4:e2b"]
    assert controller.gemmaModel == "gemma4:e2b"


def test_modelo_do_gemma_vazio_nao_e_gravado(qapp: Any) -> None:
    saved: list[str] = []
    controller = SettingsController(
        gemini_model="",
        key_saved=False,
        claude_auth="login do Claude Code (assinatura)",
        on_save=lambda model, key: None,
        gemma_model="gemma4:e4b",
        on_save_gemma=saved.append,
    )

    controller.saveGemma("   ")

    assert saved == []
    assert controller.gemmaModel == "gemma4:e4b"
