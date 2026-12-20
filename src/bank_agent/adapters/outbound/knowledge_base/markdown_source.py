"""MarkdownDocumentSource: carga `data/kb/*.md` (un archivo por documento)."""

from dataclasses import dataclass, field
from pathlib import Path

from bank_agent.application.ports import DocumentFormatError
from bank_agent.domain.models import Document, Section, content_hash


@dataclass(slots=True)
class _Draft:
    """Sección `##` en construcción."""

    name: str
    own: list[str] = field(default_factory=list)
    subs: list[tuple[str, list[str]]] = field(default_factory=list)

    def has_text(self) -> bool:
        return any(line.strip() for line in self.own) or any(
            line.strip() for _, lines in self.subs for line in lines
        )


def _join(lines: list[str]) -> str:
    return "\n".join(lines).strip()


def parse_document(document_id: str, raw: str, *, filename: str) -> Document:
    """Convierte Markdown en `Document`; lanza `DocumentFormatError` nombrando archivo y defecto."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")

    titles = [line for line in lines if line.startswith("# ")]
    first = next((line for line in lines if line.strip()), "")
    if not titles or not first.startswith("# "):
        raise DocumentFormatError(f"{filename}: título ausente (falta la línea '# <título>')")
    if len(titles) > 1:
        raise DocumentFormatError(f"{filename}: título duplicado (más de una línea '# ')")
    title = first[2:].strip()
    if not title:
        raise DocumentFormatError(f"{filename}: título ausente (la línea '# ' está vacía)")

    drafts: list[_Draft] = []
    for line in lines[lines.index(first) + 1 :]:
        if line.startswith("## "):
            drafts.append(_Draft(name=line[3:].strip()))
        elif line.startswith("### "):
            if not drafts:
                raise DocumentFormatError(f"{filename}: subsección sin sección '##' previa")
            drafts[-1].subs.append((line[4:].strip(), []))
        elif drafts:
            target = drafts[-1].subs[-1][1] if drafts[-1].subs else drafts[-1].own
            target.append(line)

    if not drafts:
        raise DocumentFormatError(f"{filename}: sin secciones (falta '## <sección>')")

    sections: list[Section] = []
    seen: set[str] = set()
    for draft in drafts:
        if draft.name in seen:
            raise DocumentFormatError(f"{filename}: sección duplicada '{draft.name}'")
        seen.add(draft.name)
        if not draft.name or not draft.has_text():
            raise DocumentFormatError(f"{filename}: sección vacía '{draft.name}'")
        if _join(draft.own):
            sections.append(Section(draft.name, _join(draft.own)))
        for sub_name, sub_lines in draft.subs:
            if not sub_name or not _join(sub_lines):
                raise DocumentFormatError(f"{filename}: sección vacía '{draft.name} > {sub_name}'")
            sections.append(Section(f"{draft.name} > {sub_name}", _join(sub_lines)))

    return Document(document_id, title, tuple(sections), content_hash(text))


class MarkdownDocumentSource:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    async def list_documents(self) -> list[Document]:
        """Documentos en orden ascendente de `document_id`."""
        documents: list[Document] = []
        for path in sorted(self._directory.glob("*.md"), key=lambda p: p.stem):
            try:
                raw = path.read_text(encoding="utf-8")
            except UnicodeDecodeError as error:
                raise DocumentFormatError(f"{path.name}: no está codificado en UTF-8") from error
            documents.append(parse_document(path.stem, raw, filename=path.name))
        return documents
