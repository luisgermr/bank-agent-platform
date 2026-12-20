"""KB-1..KB-6: base documental y MarkdownDocumentSource."""

import re
from pathlib import Path

import pytest

from bank_agent.adapters.outbound.knowledge_base.markdown_source import (
    MarkdownDocumentSource,
    parse_document,
)
from bank_agent.application.ports import DocumentFormatError
from bank_agent.domain.text import normalize_words

ROOT = Path(__file__).resolve().parents[2]
KB_DIR = ROOT / "data" / "kb"
FIXTURE_KB_DIR = ROOT / "tests" / "fixtures" / "kb"
ALLOWED_NAMES_FILE = ROOT / "tests" / "fixtures" / "kb_allowed_names.txt"

EXPECTED_SECTIONS: dict[str, tuple[str, ...]] = {
    "cuenta-sueldo": ("Qué es", "Requisitos", "Beneficios"),
    "cuenta-ahorros": ("Qué es", "Tasa de interés", "Cómo abrirla"),
    "cuenta-corriente": ("Qué es", "Chequera", "Requisitos"),
    "tarjeta-debito": ("Qué es", "Compras en el extranjero", "Reposición"),
    "tarjeta-credito": ("Qué es", "Línea de crédito", "Fecha de pago"),
    "tarjeta-credito-oro": ("Beneficios de viaje", "Requisitos"),
    "prestamo-personal": ("Qué es", "Requisitos", "Plazos y tasas", "Seguro de desgravamen"),
    "prestamo-vehicular": ("Qué es", "Cuota inicial", "Plazos"),
    "bloqueo-tarjeta": ("Cuándo bloquear", "Pasos para bloquear", "Después del bloqueo"),
    "reclamos": ("Cómo presentar un reclamo", "Plazos de respuesta", "Seguimiento"),
    "horarios": ("Agencias", "Banca telefónica", "Banca por internet"),
    "comisiones": ("Cuenta Sueldo", "Cuenta de Ahorros", "Tarjetas", "Transferencias"),
}

REAL_ENTITIES = [
    "BBVA",
    "Santander",
    "BCP",
    "Interbank",
    "Scotiabank",
    "Bancolombia",
    "Itaú",
    "HSBC",
    "Citibank",
    "Pichincha",
    "BanBif",
    "Banorte",
    "Banamex",
    "CaixaBank",
    "Sabadell",
    "Banco de Chile",
    "Banco de la Nación",
    "Mibanco",
    "Visa",
    "Mastercard",
    "American Express",
    "Diners",
]

AMOUNT = re.compile(r"S/ \d{1,3}(?:\.\d{3})*,\d{2}")


def _kb_files() -> list[Path]:
    return sorted(KB_DIR.glob("*.md")) + sorted(FIXTURE_KB_DIR.glob("*.md"))


async def test_kb_1_carga_12_documentos_con_secciones() -> None:
    """KB-1."""
    documents = await MarkdownDocumentSource(KB_DIR).list_documents()
    assert [d.document_id for d in documents] == sorted(EXPECTED_SECTIONS)
    assert len(documents) == 12
    for document in documents:
        assert document.title
        names = [s.name for s in document.sections]
        for expected in EXPECTED_SECTIONS[document.document_id]:
            assert expected in names, (document.document_id, expected)


def _contains_phrase(words: tuple[str, ...], phrase: tuple[str, ...]) -> bool:
    size = len(phrase)
    return any(words[i : i + size] == phrase for i in range(len(words) - size + 1))


def test_kb_2_sin_entidades_reales() -> None:
    """KB-2: ninguna entidad real, como palabra completa o secuencia contigua."""
    for path in sorted(KB_DIR.glob("*.md")):
        words = normalize_words(path.read_text(encoding="utf-8"))
        for entity in REAL_ENTITIES:
            assert not _contains_phrase(words, normalize_words(entity)), (path.name, entity)


def test_kb_2_la_busqueda_es_por_palabra_completa() -> None:
    """KB-2: «Visa» no coincide con «revisa»."""
    assert not _contains_phrase(normalize_words("el equipo revisa"), normalize_words("Visa"))
    assert _contains_phrase(normalize_words("tarjeta Visa gold"), normalize_words("Visa"))


@pytest.mark.parametrize(
    ("name", "content", "defect"),
    [
        ("sin-titulo.md", "## Sección\nTexto.\n", "título ausente"),
        ("dos-titulos.md", "# Uno\n## Sec\nTexto.\n# Dos\n", "título duplicado"),
        ("sin-secciones.md", "# Uno\nTexto suelto.\n", "sin secciones"),
        ("seccion-vacia.md", "# Uno\n## Sec\n\n## Otra\nTexto.\n", "sección vacía"),
    ],
)
async def test_kb_3_formato_invalido_nombra_archivo_y_defecto(
    tmp_path: Path, name: str, content: str, defect: str
) -> None:
    """KB-3."""
    (tmp_path / name).write_text(content, encoding="utf-8")
    with pytest.raises(DocumentFormatError) as error:
        await MarkdownDocumentSource(tmp_path).list_documents()
    assert name in str(error.value)
    assert defect in str(error.value)


def test_kb_3_subseccion_y_crlf() -> None:
    document = parse_document(
        "d", "# T\r\n\r\n## S\r\nintro\r\n### Sub\r\ncuerpo\r\n", filename="d.md"
    )
    assert [(s.name, s.text) for s in document.sections] == [("S", "intro"), ("S > Sub", "cuerpo")]


def test_kb_3_seccion_duplicada_nombra_archivo_y_defecto() -> None:
    with pytest.raises(DocumentFormatError, match=r"d\.md.*sección duplicada 'S'"):
        parse_document("d", "# T\n## S\na\n## S\nb\n", filename="d.md")


async def test_kb_3_documento_no_utf8_nombra_archivo(tmp_path: Path) -> None:
    (tmp_path / "roto.md").write_bytes(b"# T\n## S\ncaf\xe9\n")
    with pytest.raises(DocumentFormatError, match=r"roto\.md.*UTF-8"):
        await MarkdownDocumentSource(tmp_path).list_documents()


@pytest.mark.parametrize(
    "content",
    ["# T\n### Sub\ntexto\n", "# T\n## S\n### Sub\n\n", "# \n## S\ntexto\n"],
)
def test_kb_3_otros_defectos(content: str) -> None:
    with pytest.raises(DocumentFormatError):
        parse_document("d", content, filename="d.md")


async def test_kb_4_mantenimiento_con_importe_solo_en_cuenta_sueldo() -> None:
    """KB-4."""
    documents = await MarkdownDocumentSource(KB_DIR).list_documents()
    for document in documents:
        for section in document.sections:
            both = "mantenimiento" in section.text.lower() and "S/" in section.text
            if document.document_id == "comisiones" and section.name == "Cuenta Sueldo":
                assert both
                assert section.text.startswith("Mantenimiento mensual: S/ 8,00.")
            else:
                assert not both, (document.document_id, section.name)


_SENTENCE_END = re.compile(r"(?:[.?!:] |[¿¡])$")
_WORD = re.compile(r"[A-Za-zÁÉÍÓÚÑáéíóúñü]+")
_LINE_MARKER = re.compile(r"^\s*(?:#+\s*|[-*]\s+|\d+\.\s+)?")


def _capitalized_names(text: str) -> set[str]:
    names: set[str] = set()
    for line in text.splitlines():
        body = line[_LINE_MARKER.match(line).end() :]  # type: ignore[union-attr]  # el patrón siempre coincide
        for index, match in enumerate(_WORD.finditer(body)):
            word = match.group()
            if index == 0 or not word[0].isupper():
                continue
            if _SENTENCE_END.search(body[: match.start()]):
                continue
            names.add(word)
    return names


def test_kb_5_nombres_propios_solo_de_la_lista_blanca() -> None:
    """KB-5: palabras con mayúscula fuera de inicio de línea o de frase."""
    allowed = {line.strip() for line in ALLOWED_NAMES_FILE.read_text(encoding="utf-8").splitlines()}
    allowed.discard("")
    assert not {normalize_words(name) for name in allowed} & {
        normalize_words(entity) for entity in REAL_ENTITIES
    }
    for path in _kb_files():
        found = _capitalized_names(path.read_text(encoding="utf-8"))
        assert found <= allowed, (path.name, sorted(found - allowed))


def test_kb_5_el_extractor_detecta_nombres_nuevos() -> None:
    found = _capitalized_names("Hola, dijo Pedro. Luego Ana: Juan ¿Eva? vino.")
    assert found == {"Pedro", "Ana"}


def test_kb_6_importes_con_formato() -> None:
    """KB-6: toda aparición de `S/` es un importe válido."""
    for path in sorted(KB_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        assert text.count("S/") == len(AMOUNT.findall(text)), path.name
