"""Comandos de `bank-agent`. Solo validan argumentos, llaman al caso de uso y mapean la salida."""

import argparse
import asyncio
import logging
import sys
from collections.abc import Callable, Sequence

from bank_agent.application.errors import ConfigurationError
from bank_agent.application.index_knowledge_base import EmptyKnowledgeBaseError, IndexKnowledgeBase
from bank_agent.application.ports import DocumentFormatError, IndexNotFoundError, ModelProviderError

EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_CONFIG = 2

logger = logging.getLogger("bank_agent.cli")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bank-agent", description="Agente bancario ficticio")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("index", help="indexa la base documental (idempotente)")
    commands.add_parser("serve", help="arranca el servicio REST")
    return parser


def run_index(factory: Callable[[], IndexKnowledgeBase], kb_dir: str) -> int:
    try:
        use_case = factory()
        logger.info("indexación iniciada")
        report = asyncio.run(use_case.execute())
    except ConfigurationError as error:
        print(error, file=sys.stderr)
        return EXIT_CONFIG
    except EmptyKnowledgeBaseError:
        print(f"no hay documentos en {kb_dir}", file=sys.stderr)
        return EXIT_CONFIG
    except DocumentFormatError as error:
        print(f"documento mal formado: {error}", file=sys.stderr)
        return EXIT_CONFIG
    except ModelProviderError:
        print(
            "fallo del proveedor de embeddings; repite el comando (es idempotente)", file=sys.stderr
        )
        return EXIT_FAILURE
    logger.info("indexación terminada")
    print(
        f"añadidos={report.added} actualizados={report.updated} "
        f"sin_cambios={report.unchanged} eliminados={report.removed} "
        f"fragmentos={report.chunks}"
    )
    return EXIT_OK


def run_serve(starter: Callable[[], None]) -> int:
    try:
        starter()
    except (ConfigurationError, IndexNotFoundError) as error:
        print(error, file=sys.stderr)
        return EXIT_CONFIG
    return EXIT_OK


def parse_command(argv: Sequence[str]) -> str:
    """Devuelve el comando; `argparse` termina con código 2 si es inválido."""
    return str(build_parser().parse_args(list(argv)).command)
