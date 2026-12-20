"""Punto de entrada `bank-agent`: compone la configuración y delega en la CLI."""

import io
import sys
from collections.abc import Mapping, Sequence

from bank_agent.adapters.inbound.cli.main import EXIT_CONFIG, parse_command, run_index, run_serve
from bank_agent.application.errors import ConfigurationError
from bank_agent.bootstrap.container import build_index_knowledge_base
from bank_agent.bootstrap.server import serve
from bank_agent.bootstrap.settings import load_settings


def _utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")


def main(argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None) -> int:
    _utf8_streams()
    command = parse_command(sys.argv[1:] if argv is None else argv)
    try:
        settings = load_settings(env)
    except ConfigurationError as error:
        print(error, file=sys.stderr)
        return EXIT_CONFIG
    if command == "index":
        return run_index(lambda: build_index_knowledge_base(settings), str(settings.kb_dir))
    return run_serve(lambda: serve(settings))
