"""API-1..11, TRC-2, TRC-4, CFG-1, CFG-2, CFG-5, CFG-6 sobre la app compuesta con `fake`."""

import json
import logging
import re
import sqlite3
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import httpx
import pytest
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from bank_agent.adapters.outbound.models.fake import HashingEmbedder
from bank_agent.bootstrap.entrypoint import main
from bank_agent.bootstrap.server import build_app
from bank_agent.bootstrap.settings import load_settings
from tests.unit.application.doubles import RAG_1, FailingSearchIndex, kb_index

ROOT = Path(__file__).resolve().parents[2]
QUESTION_API_1 = "¿Cuánto cuesta el mantenimiento de la cuenta sueldo?"
TRACE_ID = re.compile(r"^[0-9a-f]{32}$")


@pytest.fixture(scope="module")
def index_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("index")
    env = {"BAP_INDEX_DIR": str(directory), "BAP_KB_DIR": str(ROOT / "data" / "kb")}
    assert main(["index"], env) == 0
    return directory


@pytest.fixture
def exporter() -> Iterator[InMemorySpanExporter]:
    memory = InMemorySpanExporter()
    yield memory
    memory.clear()


def _env(index_dir: Path, **extra: str) -> dict[str, str]:
    return {"BAP_INDEX_DIR": str(index_dir), **extra}


async def _client(app: object) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)  # type: ignore[arg-type]  # FastAPI es ASGI
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def client(
    index_dir: Path, exporter: InMemorySpanExporter
) -> AsyncIterator[httpx.AsyncClient]:
    app = build_app(
        load_settings(_env(index_dir)),
        extra_processors=[SimpleSpanProcessor(exporter)],
        console=False,
    )
    async for item in _client(app):
        yield item


async def _post(client: httpx.AsyncClient, body: object) -> httpx.Response:
    return await client.post("/v1/questions", json=body)


def _fields(response: httpx.Response) -> list[str]:
    assert response.json()["error"]["code"] == "validation_error"
    return [d["field"] for d in response.json()["error"]["details"]]


async def test_api_1_pregunta_respondida_con_fuentes(client: httpx.AsyncClient) -> None:
    response = await _post(client, {"customer_id": "cli-001", "question": QUESTION_API_1})
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "answered"
    assert "8,00" in body["answer"]
    assert {
        "document_id": "comisiones",
        "document_title": "Comisiones",
        "section": "Cuenta Sueldo",
    } in body["sources"]
    assert TRACE_ID.match(body["trace_id"])


async def test_respuestas_de_negocio_sin_fuentes(client: httpx.AsyncClient) -> None:
    for question, status in [
        ("¿Tienen seguro de mascotas?", "no_information"),
        ("¿Cuál es mi saldo?", "out_of_scope"),
    ]:
        body = (await _post(client, {"customer_id": "a", "question": question})).json()
        assert body["status"] == status
        assert body["sources"] == []
        assert body["answer"]


async def test_api_2_sin_customer_id(client: httpx.AsyncClient) -> None:
    response = await _post(client, {"question": "hola"})
    assert response.status_code == 422
    assert _fields(response) == ["customer_id"]


async def test_api_3_sin_question(client: httpx.AsyncClient) -> None:
    response = await _post(client, {"customer_id": "a"})
    assert response.status_code == 422
    assert _fields(response) == ["question"]


async def test_api_4_solo_espacios_es_invalida_y_un_caracter_se_acepta(
    client: httpx.AsyncClient,
) -> None:
    blank = await _post(client, {"customer_id": "a", "question": "   "})
    assert blank.status_code == 422
    assert _fields(blank) == ["question"]
    assert (await _post(client, {"customer_id": "a", "question": "?"})).status_code == 200


async def test_api_4_caracteres_de_control_en_los_extremos(client: httpx.AsyncClient) -> None:
    """Python trata \\x1c-\\x1f como espacio: el DTO recorta igual que el dominio."""
    ok = await _post(client, {"customer_id": "a", "question": "hola\x1f"})
    assert ok.status_code == 200
    only = await _post(client, {"customer_id": "a", "question": "\x1f"})
    assert only.status_code == 422
    assert _fields(only) == ["question"]


async def test_api_5_longitud_maxima_de_la_pregunta(client: httpx.AsyncClient) -> None:
    assert (await _post(client, {"customer_id": "a", "question": "a" * 1000})).status_code == 200
    over = await _post(client, {"customer_id": "a", "question": "a" * 1001})
    assert over.status_code == 422
    assert _fields(over) == ["question"]
    padded = await _post(client, {"customer_id": "a", "question": "  " + "a" * 1000 + "  "})
    assert padded.status_code == 200


@pytest.mark.parametrize(
    ("customer_id", "status"),
    [("a", 200), ("x" * 64, 200), ("x" * 65, 422), ("", 422), ("cli 001", 422)],
)
async def test_api_6_formato_de_customer_id(
    client: httpx.AsyncClient, customer_id: str, status: int
) -> None:
    response = await _post(client, {"customer_id": customer_id, "question": "hola"})
    assert response.status_code == status
    if status == 422:
        assert _fields(response) == ["customer_id"]


async def test_api_7_campo_extra_prohibido(client: httpx.AsyncClient) -> None:
    response = await _post(client, {"customer_id": "a", "question": "hola", "channel": "web"})
    assert response.status_code == 422
    assert _fields(response) == ["channel"]


async def test_api_8_cuerpo_que_no_es_json(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/v1/questions", content=b"esto no es json", headers={"content-type": "application/json"}
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert TRACE_ID.match(error["trace_id"])
    assert error["details"]
    assert "esto no es json" not in response.text


async def test_api_8_cuerpo_con_bytes_que_no_son_utf8(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/v1/questions",
        content=b'{"customer_id": "a", "question": "' + "¿qué?".encode("latin-1") + b'"}',
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422
    assert _fields(response) == ["body"]
    assert TRACE_ID.match(response.json()["error"]["trace_id"])


async def test_api_9_error_no_previsto_es_500_sin_detalles_internos(
    index_dir: Path, exporter: InMemorySpanExporter
) -> None:
    index = FailingSearchIndex(HashingEmbedder().embedder_id)
    app = build_app(
        load_settings(_env(index_dir)),
        index,
        extra_processors=[SimpleSpanProcessor(exporter)],
        console=False,
    )
    async for client in _client(app):
        response = await _post(client, {"customer_id": "a", "question": QUESTION_API_1})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    for forbidden in ("Traceback", "RuntimeError", "bank_agent", "fallo interno"):
        assert forbidden not in response.text


async def test_api_10_openapi_y_health(client: httpx.AsyncClient) -> None:
    assert (await client.get("/health")).json() == {"status": "ok"}
    spec = (await client.get("/openapi.json")).json()
    operation = spec["paths"]["/v1/questions"]["post"]
    assert "200" in operation["responses"]
    assert "422" in operation["responses"]
    schemas = spec["components"]["schemas"]
    request = schemas["QuestionRequestDTO"]
    assert request["additionalProperties"] is False
    assert set(request["required"]) == {"customer_id", "question"}
    assert request["properties"]["customer_id"]["pattern"] == "^[A-Za-z0-9_-]{1,64}$"
    assert request["properties"]["question"]["maxLength"] == 1000
    assert request["properties"]["question"]["minLength"] == 1
    assert schemas["AnswerResponseDTO"]["properties"]["status"]["enum"] == [
        "answered",
        "no_information",
        "out_of_scope",
        "degraded",
    ]
    assert "/health" in spec["paths"]


async def test_api_11_cuerpo_vacio_da_dos_detalles(client: httpx.AsyncClient) -> None:
    response = await _post(client, {})
    assert response.status_code == 422
    assert sorted(_fields(response)) == ["customer_id", "question"]
    assert len(response.json()["error"]["details"]) == 2


async def test_ruta_inexistente_usa_la_forma_de_error(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/nada")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert TRACE_ID.match(response.json()["error"]["trace_id"])


async def test_trc_2_el_trace_id_es_el_de_los_tramos_exportados(
    client: httpx.AsyncClient, exporter: InMemorySpanExporter
) -> None:
    for body in (
        {"customer_id": "a", "question": QUESTION_API_1},
        {"customer_id": "a", "question": "¿Cuál es mi saldo?"},
        {"customer_id": "a"},
    ):
        exporter.clear()
        response = await _post(client, body)
        trace_id = (
            response.json()["trace_id"]
            if response.status_code == 200
            else response.json()["error"]["trace_id"]
        )
        spans = exporter.get_finished_spans()
        assert spans
        assert {format(s.context.trace_id, "032x") for s in spans if s.context} == {trace_id}


def _everything_exported(exporter: InMemorySpanExporter) -> str:
    return json.dumps(
        [
            [s.name, dict(s.attributes or {}), [dict(e.attributes or {}) for e in s.events]]
            for s in exporter.get_finished_spans()
        ],
        default=str,
        ensure_ascii=False,
    )


async def test_trc_4_sin_captura_no_hay_contenido_en_trazas_ni_logs(
    client: httpx.AsyncClient,
    exporter: InMemorySpanExporter,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    response = await _post(client, {"customer_id": "cli-001", "question": QUESTION_API_1})
    answer = response.json()["answer"]
    exported = _everything_exported(exporter)
    logs = "\n".join(record.getMessage() for record in caplog.records)
    assert "POST" in exported  # el tramo de servidor HTTP está exportado
    for haystack in (exported, logs):
        assert QUESTION_API_1 not in haystack
        assert answer not in haystack
        assert "cli-001" not in haystack
        assert "mantenimiento de la cuenta" not in haystack


async def test_trc_4_con_captura_solo_answer_question_lleva_contenido(
    index_dir: Path, exporter: InMemorySpanExporter
) -> None:
    app = build_app(
        load_settings(_env(index_dir, BAP_TELEMETRY_CAPTURE_CONTENT="true")),
        extra_processors=[SimpleSpanProcessor(exporter)],
        console=False,
    )
    async for client in _client(app):
        response = await _post(client, {"customer_id": "cli-001", "question": QUESTION_API_1})
    spans = {s.name: dict(s.attributes or {}) for s in exporter.get_finished_spans()}
    assert spans["answer_question"]["bank_agent.question"] == QUESTION_API_1
    assert spans["answer_question"]["bank_agent.answer"] == response.json()["answer"]
    assert "cli-001" not in _everything_exported(exporter)


async def test_cfg_2_con_fake_y_sin_claves_responde_health(
    index_dir: Path, exporter: InMemorySpanExporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("LOGFIRE_TOKEN", raising=False)
    app = build_app(load_settings(_env(index_dir)), console=False)
    async for client in _client(app):
        assert (await client.get("/health")).status_code == 200


def test_cfg_1_openai_sin_clave_termina_con_2_sin_imprimir_el_token(
    index_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = _env(index_dir, BAP_MODEL_PROVIDER="openai", LOGFIRE_TOKEN="tok-prueba-123")
    assert main(["serve"], env) == 2
    err = capsys.readouterr().err
    assert "OPENAI_API_KEY" in err
    assert "tok-prueba-123" not in err


def test_cfg_5_sin_indice_termina_con_2_y_menciona_index(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["serve"], {"BAP_INDEX_DIR": str(tmp_path / "vacio")}) == 2
    assert "bank-agent index" in capsys.readouterr().err


def test_cfg_6_indice_de_otro_embedder_termina_con_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    other = tmp_path / "fake-hashing-512-v1.sqlite"
    with sqlite3.connect(other) as conn:
        conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.execute("INSERT INTO meta VALUES ('embedder_id', 'otro-embedder')")
        conn.execute("INSERT INTO meta VALUES ('schema_version', '1')")
    conn.close()
    assert main(["serve"], {"BAP_INDEX_DIR": str(tmp_path)}) == 2
    assert "bank-agent index" in capsys.readouterr().err


def test_el_servicio_escucha_solo_en_localhost() -> None:
    from bank_agent.bootstrap.server import HOST

    assert HOST == "127.0.0.1"
    assert kb_index() is not None and RAG_1
