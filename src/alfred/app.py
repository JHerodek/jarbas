"""Entrada do Alfred (comando `alfred`).

Carrega a configuração, registra as extensões, sobe o servidor do OpenJarvis em
127.0.0.1 com o motor ativo da configuração (preset em `alfred.engines`),
serve a interface e abre o navegador.
"""

from __future__ import annotations

import logging
import os
import sqlite3
import threading
import webbrowser
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from openjarvis.engine._stubs import InferenceEngine
from openjarvis.server.app import create_app
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from alfred.automations.app_scheduler import (
    funcoes_do_agendador,
    iniciar_agendador,
    preparar_automacoes,
)
from alfred.automations.rotas import registrar_rotas_automacoes
from alfred.channels import CanalWhatsApp, estado_do_pareamento
from alfred.chat import NOMES_DE_REDE, conferir_origem, registrar_rotas_chat
from alfred.chatgpt_login import GerenteChatGPT, registrar_rotas_chatgpt
from alfred.config import (
    VARIAVEL_CHAVE_GEMINI,
    ConfiguracaoAlfred,
    criar_pastas,
    pasta_dados,
)
from alfred.configuracoes import LoginM365, registrar_rotas
from alfred.diagnostico import registrar_rotas_diagnostico
from alfred.engines import (
    ErroChaveAusente,
    ErroPreset,
    criar_motor_nuvem,
    preparar_ambiente,
    resolver,
)
from alfred.engines.chatgpt import ErroChatGPT
from alfred.engines.chatgpt_auth import ErroLoginChatGPT
from alfred.engines.modelo_rapido import Reavaliador, escolher_com_descoberta
from alfred.engines.offline_queue import Avisos, Executor, FilaOffline, ResumoProcessamento
from alfred.engines.router import ErroSemMotor, sonda_padrao
from alfred.extensions import registrar_extensoes
from alfred.logs import configurar_logs, registrar_rotas_log
from alfred.node_embutido import garantir_node_no_path
from alfred.openai_chave import GerenteOpenAI, registrar_rotas_openai
from alfred.programas import registrar_rotas_programas
from alfred.servicos import Servicos
from alfred.telemetry import coletar_recursos
from alfred.tools.confirm import ChamadaFerramenta, PortaoConfirmacao
from alfred.tools.rotas import registrar_rotas_ferramentas
from alfred.voice.piper_local import MotorVoz, PiperLocal
from alfred.voice.rotas import registrar_rotas_voz
from alfred.voice.sapi_windows import SapiWindows
from alfred.voice.stt import criar_backend_local

HOST_CHATGPT = "api.openai.com"
HOST = "127.0.0.1"
PORTA = 8765
VARIAVEL_SEM_NAVEGADOR = "ALFRED_SEM_NAVEGADOR"
# Fixa o modelo do Gemini e desliga a escolha automática do mais rápido.
VARIAVEL_MODELO_GEMINI = "ALFRED_MODELO_GEMINI"
# Origens aceitas nas rotas que confirmam ações: só a própria interface local.
# Só o próprio computador: um site que aponte seu DNS para 127.0.0.1 (DNS rebinding) chega com o
# Host dele e é recusado, mesmo nos GET que o navegador manda sem cabeçalho Origin.
HOSTS_PERMITIDOS = ("127.0.0.1", "localhost")
ORIGENS_PERMITIDAS = frozenset({f"http://{HOST}:{PORTA}", f"http://localhost:{PORTA}"})
PASTA_INTERFACE = Path(__file__).resolve().parents[2] / "frontend" / "dist"
# A fila tenta de novo a cada minuto (spec ligar-tudo, F7-T06).
INTERVALO_FILA_SEGUNDOS = 60
MENSAGEM_PEDIDO_PRONTO = "Pedido feito offline, agora com a conexão:\n{saida}"
log = logging.getLogger(__name__)


def criar_executor_da_fila(portao: PortaoConfirmacao) -> Executor:
    """Roda um pedido guardado pela leitura de rede, sempre pelo portão."""

    def executar(tipo: str, carga: dict[str, Any]) -> str | None:
        if tipo not in NOMES_DE_REDE:
            raise ValueError(f"Pedido fora da lista da fila: {tipo}")
        resultado = portao.solicitar(ChamadaFerramenta(tipo, carga))
        if not resultado.executada:
            raise ValueError(f"{tipo} não roda direto: a fila só faz leitura.")
        return MENSAGEM_PEDIDO_PRONTO.format(saida=resultado.saida or "")

    return executar


def ciclo_da_fila(
    fila: FilaOffline,
    executor: Executor,
    avisos: Avisos,
    *,
    rede: Callable[[], bool] = sonda_padrao,
) -> ResumoProcessamento | None:
    """Uma rodada: se há pedidos e a rede voltou, roda e publica os resultados como avisos."""
    if not fila.pendentes():
        return None
    resumo = fila.processar(executor, rede_disponivel=rede())
    avisos.adicionar(resumo.resultados)
    return resumo


def iniciar_fila(
    fila: FilaOffline,
    executor: Executor,
    avisos: Avisos,
    *,
    rede: Callable[[], bool] = sonda_padrao,
    intervalo_segundos: float = INTERVALO_FILA_SEGUNDOS,
) -> threading.Thread:
    """Thread de fundo que roda a fila offline a cada `intervalo_segundos`."""
    parar = threading.Event()

    def laco() -> None:
        while not parar.wait(intervalo_segundos):
            try:
                ciclo_da_fila(fila, executor, avisos, rede=rede)
            except Exception:
                log.exception("Falha ao rodar a fila offline; tenta de novo no próximo ciclo.")

    thread = threading.Thread(target=laco, name="fila-offline", daemon=True)
    thread.start()
    return thread


# Rotas que a tela consulta a cada poucos segundos: sem filtro, elas enchem o log do servidor
# e escondem os erros de verdade.
ROTAS_DE_CONSULTA_FREQUENTE = (
    "/alfred/telemetria",
    "/alfred/voz/disponivel",
    "/alfred/motor",
    "/alfred/avisos",
    "/v1/approvals/pending",
    "/v1/savings",
    "/health",
)


class FiltroAcessosRepetidos(logging.Filter):
    """Tira do log de acessos os GET de consulta frequente que deram certo (status 2xx)."""

    def filter(self, record: logging.LogRecord) -> bool:
        argumentos = record.args
        if not isinstance(argumentos, tuple) or len(argumentos) < 5:
            return True
        _cliente, metodo, caminho, _versao, status = argumentos[:5]
        rota = str(caminho).split("?", 1)[0]
        ok = isinstance(status, int) and 200 <= status < 300
        return not (metodo == "GET" and ok and rota in ROTAS_DE_CONSULTA_FREQUENTE)


class InterfaceComRotas(StaticFiles):
    """Serve a interface e devolve `index.html` nas rotas da tela (ex.: `/whatsapp`).

    Sem isso, recarregar a página (Ctrl+R) em qualquer aba que não seja o Chat dava 404. Rotas
    da API e arquivos que não existem (com extensão) continuam dando 404.
    """

    async def get_response(self, path: str, scope: Any) -> Any:
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as erro:
            # No Windows o Starlette entrega o caminho com barras invertidas.
            caminho = path.replace("\\", "/")
            e_rota_da_tela = "." not in caminho.rsplit("/", 1)[-1] and not caminho.startswith(
                ("alfred/", "v1/")
            )
            if erro.status_code == 404 and e_rota_da_tela:
                return await super().get_response("index.html", scope)
            raise


def construir_app(
    *,
    motor: InferenceEngine,
    modelo: str,
    nome_motor: str = "nuvem",
    pasta_interface: Path | None = None,
    estado_motor: Callable[[], dict[str, Any]] | None = None,
    canal_whatsapp: CanalWhatsApp | None = None,
    abrir_banco: Callable[[], sqlite3.Connection] | None = None,
    login_m365: LoginM365 | None = None,
    ambiente: Mapping[str, str] | None = None,
    servicos: Servicos | None = None,
    avisos: Avisos | None = None,
    gerente_chatgpt: GerenteChatGPT | None = None,
    gerente_openai: GerenteOpenAI | None = None,
    ao_mudar_motor: Callable[[str], bool] | None = None,
    ao_mudar_chave: Callable[[str], bool] | None = None,
) -> FastAPI:
    """Monta a aplicação: extensões, servidor do OpenJarvis, estado do motor e interface."""
    registrar_extensoes()
    app: FastAPI = create_app(motor, modelo, engine_name=nome_motor)
    # Os serviços do app ficam disponíveis para as rotas que vêm nas próximas tarefas (F7-T02...).
    app.state.servicos = servicos
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(HOSTS_PERMITIDOS))

    @app.middleware("http")
    async def permitir_imagens_e_fontes_embutidas(
        requisicao: Request, proxima: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # A política do OpenJarvis só aceita 'self', e o navegador então recusa a textura de fundo
        # e a fonte que a interface traz embutidas (data:). Soma só imagem e fonte, nada de script.
        resposta = await proxima(requisicao)
        politica = resposta.headers.get("content-security-policy")
        if politica and "img-src" not in politica:
            resposta.headers["content-security-policy"] = (
                f"{politica}; img-src 'self' data: blob:; font-src 'self' data:"
            )
        return resposta

    # O /health do OpenJarvis devolve 503 quando o motor está fora (sem internet e sem Foundry),
    # e o Electron usa esse endereço para saber se o servidor subiu: sem internet o Alfred nem
    # abria. Aqui "saudável" quer dizer só "o servidor responde"; o motor tem rota própria.
    @app.get("/health")
    def saude() -> dict[str, str]:
        return {"status": "ok"}

    # A rota do OpenJarvis fica dentro de um roteador incluído; a primeira que casa vence.
    app.router.routes.insert(0, app.router.routes.pop())

    @app.get("/v1/managed-agents")
    def agentes_gerenciados() -> dict[str, list[object]]:
        # O painel lateral conta "ferramentas ativas" por aqui. O Alfred não usa os agentes
        # gerenciados do OpenJarvis (as automações têm tela própria): a lista é sempre vazia.
        return {"agents": []}

    @app.exception_handler(ErroSemMotor)
    async def sem_motor(_requisicao: Request, erro: ErroSemMotor) -> JSONResponse:
        # Sem isto o chat recebia um 500 sem texto; a tela mostra o `detail` ao usuário.
        return JSONResponse(status_code=503, content={"detail": str(erro)})

    @app.exception_handler(ErroChatGPT)
    @app.exception_handler(ErroLoginChatGPT)
    async def erro_chatgpt(_requisicao: Request, erro: Exception) -> JSONResponse:
        # A mensagem já é para o usuário e não traz token.
        return JSONResponse(status_code=503, content={"detail": str(erro)})

    @app.get("/alfred/motor")
    def estado_do_motor() -> dict[str, Any]:
        if estado_motor is not None:
            return estado_motor()
        return {"motor": nome_motor, "modelo_local": None, "nuvem_online": None}

    @app.get("/alfred/whatsapp/pareamento")
    def estado_do_pareamento_whatsapp(request: Request) -> dict[str, Any]:
        # Leitura só: o QR é credencial de pareamento, então só a própria interface pode ler.
        conferir_origem(request, ORIGENS_PERMITIDAS)
        if servicos is None:
            return estado_do_pareamento(canal_whatsapp)
        estado = estado_do_pareamento(servicos.canal_whatsapp_em_uso())
        erro = servicos.erro_whatsapp()
        if erro is not None:
            estado["erro"] = erro
        return estado

    if gerente_chatgpt is not None:
        registrar_rotas_chatgpt(app, gerente_chatgpt, origens=ORIGENS_PERMITIDAS)
    if gerente_openai is not None:
        registrar_rotas_openai(app, gerente_openai, origens=ORIGENS_PERMITIDAS)

    if abrir_banco is not None and login_m365 is not None:
        registrar_rotas(
            app,
            abrir_banco=abrir_banco,
            login_m365=login_m365,
            origens=ORIGENS_PERMITIDAS,
            ambiente=os.environ if ambiente is None else ambiente,
            ao_mudar_integracao=(
                (lambda _nome: servicos.sincronizar_whatsapp()) if servicos is not None else None
            ),
            ao_mudar_motor=ao_mudar_motor,
            ao_mudar_chave=ao_mudar_chave,
        )

    if servicos is not None:
        registrar_rotas_automacoes(
            app,
            abrir_banco=servicos.abrir_conexao,
            funcoes=funcoes_do_agendador(servicos),
            origens=ORIGENS_PERMITIDAS,
        )
        registrar_rotas_ferramentas(app, servicos=servicos, origens=ORIGENS_PERMITIDAS)
        registrar_rotas_diagnostico(app, servicos=servicos, origens=ORIGENS_PERMITIDAS)
        registrar_rotas_log(app, pasta_dados=servicos.pasta, origens=ORIGENS_PERMITIDAS)
        registrar_rotas_programas(app, servicos=servicos, origens=ORIGENS_PERMITIDAS)
        registrar_rotas_chat(
            app,
            motor=motor,
            modelo=modelo,
            portao=servicos.portao(),
            origens=ORIGENS_PERMITIDAS,
            fila=servicos.fila(),
            avisos=avisos,
            telemetria=servicos.telemetria(),
        )

        @app.get("/alfred/telemetria")
        def telemetria_do_app(request: Request) -> dict[str, Any]:
            # Só leitura de CPU, RAM e a última resposta: nada que envie dados para fora.
            conferir_origem(request, ORIGENS_PERMITIDAS)
            return servicos.telemetria().instantaneo(coletar_recursos())

        registrar_rotas_voz(
            app,
            motor=MotorVoz(PiperLocal(servicos.pasta / "voz" / "piper"), SapiWindows()),
            pasta_temp=servicos.pasta / "voz-temp",
            fabrica_escuta=criar_backend_local,
            origens=ORIGENS_PERMITIDAS,
        )

    if pasta_interface is not None and (pasta_interface / "index.html").is_file():
        app.mount("/", InterfaceComRotas(directory=pasta_interface, html=True), name="interface")
    elif pasta_interface is not None:
        logging.getLogger(__name__).warning(
            "Interface não encontrada em %s: o servidor sobe, mas a tela não abre.", pasta_interface
        )
    return app


def _motor_responses(
    motor: InferenceEngine, modelo: str | None, nome: str
) -> tuple[InferenceEngine | None, str]:
    """Modelo a usar no motor da API Responses: o escolhido na tela ou o primeiro da lista."""
    if modelo is not None:
        return motor, modelo
    try:
        modelos = motor.list_models()
    except Exception as erro:  # sem rede ou sessão/chave recusada: cai para os outros motores
        print(f"Não consegui listar os modelos de {nome}: {erro}")
        return None, ""
    if not modelos:
        print(f"{nome} não listou modelos. Escolha um nas Configurações.")
        return None, ""
    print(f"{nome}: usando o primeiro modelo da lista, {modelos[0]}.")
    return motor, str(modelos[0])


def _preparar_chatgpt(gerente: GerenteChatGPT) -> tuple[InferenceEngine | None, str]:
    """Motor do ChatGPT e o modelo a usar, ou (None, "") se não houver login ou lista de modelos."""
    if gerente.credenciais() is None:
        print(
            "Motor ChatGPT escolhido, mas não há login. Entre com o ChatGPT nas Configurações. "
            "Enquanto isso, o Alfred usa o Gemini ou o Foundry Local."
        )
        return None, ""
    return _motor_responses(gerente.criar_motor(), gerente.modelo(), "ChatGPT")


def _preparar_openai(gerente: GerenteOpenAI) -> tuple[InferenceEngine | None, str]:
    """Motor da OpenAI por chave de API e o modelo a usar, ou (None, "") se faltar a chave."""
    if gerente.chave() is None:
        print(
            "Motor OpenAI escolhido, mas falta a chave. Informe a chave da OpenAI nas "
            "Configurações. Enquanto isso, o Alfred usa o Gemini ou o Foundry Local."
        )
        return None, ""
    return _motor_responses(gerente.criar_motor(), gerente.modelo(), "OpenAI")


def _escolher_modelo_gemini(chave: str, padrao: str) -> str:
    """Mede os modelos do Gemini disponíveis para a chave e devolve o mais rápido."""
    escolha = escolher_com_descoberta(criar_motor_nuvem(), chave)
    if escolha is None:
        print(f"Não consegui medir os modelos do Gemini; usando {padrao}.")
        return padrao
    segundos = escolha.tempos[escolha.modelo]
    print(f"Gemini: o modelo mais rápido agora é {escolha.modelo} ({segundos:.1f} s).")
    return escolha.modelo


def main() -> None:
    """Ponto de entrada do comando `alfred`."""
    pasta = pasta_dados()
    criar_pastas(pasta)
    handler_log = configurar_logs(pasta)
    logging.getLogger(__name__).info("Alfred iniciando.")
    garantir_node_no_path()
    servicos = Servicos(pasta)
    servicos.sincronizar_whatsapp()
    # Agendador do app: cria o briefing padrão (desligado) e roda as automações vencidas.
    funcoes_agendadas = funcoes_do_agendador(servicos)
    preparar_automacoes(servicos.abrir_conexao, funcoes_agendadas, datetime.now())
    iniciar_agendador(servicos.abrir_conexao, funcoes_agendadas)
    # A tela mostra só a variável do usuário; `preparar_ambiente` copia a chave guardada para
    # `os.environ` e isso não pode passar por variável do usuário.
    ambiente_do_usuario = dict(os.environ)
    guardados = servicos.configuracoes_guardadas()
    # Motor escolhido na tela (padrão: Gemini). Ele é o principal; o outro vira reserva.
    motor_principal = guardados.get("motor_ativo") or ConfiguracaoAlfred().motor_ativo
    # A nuvem existe nos dois casos, então a chave do Gemini é resolvida sempre. Só um motor
    # de nuvem explícito (ex.: claude, desligado) muda o preset resolvido.
    preset_nuvem = (
        "gemini" if motor_principal in ("foundry", "chatgpt", "openai") else motor_principal
    )
    gerente_chatgpt = GerenteChatGPT(servicos.abrir_conexao)
    gerente_openai = GerenteOpenAI(servicos.abrir_conexao, ambiente=ambiente_do_usuario)
    nuvem_chatgpt: InferenceEngine | None = None
    modelo: str
    reavaliar_gemini: str | None = None
    if motor_principal == "chatgpt":
        nuvem_chatgpt, modelo_chatgpt = _preparar_chatgpt(gerente_chatgpt)
    elif motor_principal == "openai":
        nuvem_chatgpt, modelo_chatgpt = _preparar_openai(gerente_openai)
    try:
        resolvido = resolver(preset_nuvem, ambiente=os.environ, guardado=guardados)
    except ErroChaveAusente as erro:
        # Sem chave o app sobe mesmo assim: a tela de configurações é onde a chave é informada,
        # e o chat usa o Foundry Local, se houver.
        print(f"{erro} Enquanto isso, o Alfred usa o Foundry Local, se houver.")
        modelo = erro.modelo
    except ErroPreset as erro:
        print(str(erro))
        raise SystemExit(1) from erro
    else:
        preparar_ambiente(resolvido)
        modelo = resolvido.modelo
        if resolvido.nome == "gemini" and not os.environ.get(VARIAVEL_MODELO_GEMINI):
            # O Google aposenta nomes de modelo: o Alfred mede os disponíveis e usa o mais rápido.
            modelo = _escolher_modelo_gemini(resolvido.chave, modelo)
            reavaliar_gemini = resolvido.chave

    if nuvem_chatgpt is not None:
        modelo = modelo_chatgpt
        reavaliar_gemini = None
    roteador = servicos.roteador(
        preferir_local=motor_principal == "foundry",
        modelo_nuvem=modelo,
        nuvem=nuvem_chatgpt,
        sonda=(lambda: sonda_padrao(HOST_CHATGPT)) if nuvem_chatgpt is not None else None,
    )
    reavaliadores: list[Reavaliador] = []

    def iniciar_reavaliador(chave: str) -> Reavaliador:
        # Um só reavaliador vale por vez: o da chave anterior, se houver, para.
        for antigo in reavaliadores:
            antigo.parar()
        reavaliadores.clear()
        novo = Reavaliador(
            roteador,
            criar_motor_nuvem(),
            escolher=lambda motor: escolher_com_descoberta(motor, chave),
        )
        roteador.definir_ao_falhar_nuvem(novo.pedir)
        reavaliadores.append(novo)
        novo.iniciar()
        return novo

    if reavaliar_gemini is not None:
        iniciar_reavaliador(reavaliar_gemini)
    # Gemini e Foundry Local trocam na hora. Com ChatGPT/OpenAI como principal (ou ao ir para
    # eles), o motor de nuvem muda, e isso só vale na próxima abertura.
    troca_ao_vivo = motor_principal in ("gemini", "foundry")

    def aplicar_motor(novo: str) -> bool:
        if not troca_ao_vivo or novo not in ("gemini", "foundry"):
            return False
        roteador.definir_preferir_local(novo == "foundry")
        return True

    def aplicar_chave(chave: str) -> bool:
        # O motor de nuvem do OpenJarvis lê a chave só ao ser criado: recria-o com a chave nova.
        if not troca_ao_vivo:
            return False
        os.environ[VARIAVEL_CHAVE_GEMINI] = chave
        roteador.definir_nuvem(criar_motor_nuvem())
        # Sem isto o modelo ficaria no padrão, que pode estar sobrecarregado: mede e escolhe já.
        iniciar_reavaliador(chave).pedir()
        return True

    avisos = Avisos()
    iniciar_fila(servicos.fila(), criar_executor_da_fila(servicos.portao()), avisos)
    app = construir_app(
        motor=roteador,
        modelo=modelo,
        nome_motor=motor_principal,
        pasta_interface=PASTA_INTERFACE,
        estado_motor=roteador.estado,
        abrir_banco=servicos.abrir_conexao,
        login_m365=LoginM365(servicos.perfil_navegador()),
        ambiente=ambiente_do_usuario,
        servicos=servicos,
        avisos=avisos,
        gerente_chatgpt=gerente_chatgpt,
        gerente_openai=gerente_openai,
        ao_mudar_motor=aplicar_motor,
        ao_mudar_chave=aplicar_chave,
    )

    # O aplicativo desktop (Electron) abre a própria janela e sobe o servidor com esta variável.
    if os.environ.get(VARIAVEL_SEM_NAVEGADOR) != "1":
        threading.Timer(1.5, webbrowser.open, args=(f"http://{HOST}:{PORTA}/",)).start()
    logging.getLogger("uvicorn.access").addFilter(FiltroAcessosRepetidos())
    configuracao = uvicorn.Config(app, host=HOST, port=PORTA, log_level="info")
    # O uvicorn troca os handlers dos próprios loggers ao ser configurado: religa o arquivo.
    for nome in ("uvicorn", "uvicorn.access"):
        logging.getLogger(nome).addHandler(handler_log)
    uvicorn.Server(configuracao).run()
