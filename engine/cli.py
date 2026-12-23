"""Command-line client for a running Reachly server."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, get_args

from . import __version__
from .sdk import ExportKind, Operation, Reachly, ReachlyError, Source

_LISTS = {
    "leads": "lead",
    "searches": "search",
    "drafts": "draft",
    "jobs": "jobs",
    "campaigns": "campaign",
    "signals": "signal",
    "usage": "usage",
}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m engine.cli",
        description="Read workspace data or prepare prospects and drafts. Credentials come from REACHLY_URL and REACHLY_TOKEN.",
        epilog="No delivery, approval or settings commands. Run a command followed by --help for its options.",
    )
    parser.add_argument("--version", action="version", version=f"Reachly {__version__}")
    parser.add_argument("--compact", action="store_true", help="Write one line of JSON for pipelines.")
    tasks = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    tasks.add_parser("health", help="Check server and worker health, without credentials.")
    tasks.add_parser("scope", help="Show workspace ID, key scope and demo status.")
    tasks.add_parser("schema", help="Show the client's subset of the server OpenAPI schema.")
    tasks.add_parser("summary", help="Summarize the prospect pipeline and recorded usage.")
    for cmd in _LISTS:
        item = tasks.add_parser(cmd, help=f"List {cmd} as a JSON page.")
        item.add_argument("--limit", type=int, default=25, help="Records per page, from 1 to 100.")
        item.add_argument("--offset", type=int, default=0, help="Records to skip.")
        if cmd == "leads":
            item.add_argument(
                "--query", default="", help="Search company, domain, industry, contact or location."
            )
            item.add_argument("--tag", default="", help="Match one exact list tag.")
        if cmd in ("drafts", "signals", "usage"):
            item.add_argument("--lead", default="", help="Filter by lead ID.")
        if cmd in ("jobs", "campaigns"):
            item.add_argument("--status", default="", help="Match one status such as done.")
    for cmd in ("lead", "search", "draft"):
        item = tasks.add_parser(cmd, help=f"Read one {cmd} by ID.")
        item.add_argument("id")
    item = tasks.add_parser("job", help="Read job progress or wait for a terminal result.")
    item.add_argument("id")
    _wait(item)
    item = tasks.add_parser("add", help="Create or match one prospect by company and domain.")
    item.add_argument("name")
    item.add_argument("domain")
    for key in ("contact", "role", "email", "industry", "location", "source", "description"):
        item.add_argument("--" + key, default="")
    item.add_argument("--tag", action="append", default=[], help="Repeat to assign multiple list tags.")
    item = tasks.add_parser("import", help="Import a UTF-8 CSV of up to 100 prospects.")
    item.add_argument("file", help="Path or - for standard input. Include name and domain.")
    item.add_argument("--tag", default="", help="Add a list tag to every row.")
    item = tasks.add_parser("export", help="Save a CSV to a new private file.")
    item.add_argument("kind", choices=get_args(ExportKind))
    item.add_argument("file", help="New file name, or - for standard output.")
    item = tasks.add_parser(
        "discover", help="Queue a search using a configured source. May consume credits."
    )
    item.add_argument("query", help="Describe your ideal customer or supply permitted URLs.")
    item.add_argument("--provider", choices=get_args(Source), help="Defaults to the workspace source.")
    item.add_argument("--limit", type=int, default=10, help="Maximum results, from 1 to 30.")
    _wait(item)
    item = tasks.add_parser("save", help="Save selected discovery domains to the workspace.")
    item.add_argument("search_id", help="Use result.search_id from the completed discovery job.")
    item.add_argument("domains", nargs="+", help="Domains exactly as shown in the search result.")
    item.add_argument("--tag", default="")
    item = tasks.add_parser("run", help="Prepare one or more prospects. May consume provider credits.")
    item.add_argument("action", choices=get_args(Operation))
    item.add_argument("ids", nargs="+", help="One or more lead IDs, up to 100.")
    item.add_argument("--prompt", default="", help="Draft writing brief.")
    item.add_argument("--refresh", action="store_true", help="Bypass research or enrichment cache.")
    _wait(item)
    return parser


def _seconds(value: str) -> int:
    number = int(value)
    if not 1 <= number <= 3600:
        raise argparse.ArgumentTypeError("Choose a wait from 1 to 3,600 seconds.")
    return number


def _wait(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--wait",
        type=_seconds,
        nargs="?",
        const=120,
        metavar="SECONDS",
        help="Wait for each job, up to 120 seconds by default.",
    )


def _read_csv(path: str) -> str:
    if path == "-":
        data = sys.stdin.buffer.read(4_000_001)
    else:
        source = Path(path)
        if not source.is_file():
            raise ReachlyError("Choose a readable CSV file.")
        with source.open("rb") as stream:
            data = stream.read(4_000_001)
    if len(data) > 4_000_000:
        raise ReachlyError("Reduce the CSV to one million characters or fewer.")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ReachlyError("Save the CSV as UTF-8 and try again.") from None


def _save_csv(path: str, data: bytes) -> dict[str, Any] | None:
    if path == "-":
        sys.stdout.buffer.write(data)
        return None
    try:
        handle = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError:
        raise ReachlyError("That output already exists. Choose a new file name.") from None
    with os.fdopen(handle, "wb") as stream:
        stream.write(data)
    return {"file": path, "bytes": len(data)}


def _execute(api: Reachly, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.command
    if command in ("health", "scope", "schema", "summary"):
        return getattr(api, command)(), 0
    if command in _LISTS:
        return api.page(
            _LISTS[command],
            limit=args.limit,
            offset=args.offset,
            query=getattr(args, "query", ""),
            tag=getattr(args, "tag", ""),
            lead_id=getattr(args, "lead", ""),
            status=getattr(args, "status", ""),
        ), 0
    if command in ("lead", "search", "draft"):
        return api.get(command, args.id), 0
    if command == "job":
        result = api.wait(args.id, timeout=args.wait) if args.wait else api.job(args.id)
        return result, int(result["status"] in ("failed", "uncertain", "skipped"))
    if command == "add":
        return api.add_lead(
            args.name,
            args.domain,
            contact=args.contact,
            role=args.role,
            email=args.email,
            industry=args.industry,
            location=args.location,
            description=args.description,
            source=args.source,
            tags=args.tag,
        ), 0
    if command == "import":
        return api.import_csv(_read_csv(args.file), tag=args.tag), 0
    if command == "export":
        return _save_csv(args.file, api.export_csv(args.kind)), 0
    if command == "save":
        return api.save_results(args.search_id, args.domains, tag=args.tag), 0
    if command == "discover":
        queued = api.discover(args.query, provider=args.provider, limit=args.limit)
        if not args.wait:
            return queued, 0
        result = api.wait(queued["job"], timeout=args.wait)
        return result, int(result["status"] != "done")
    if command == "run":
        queued = api.run(args.action, args.ids, prompt=args.prompt, refresh=args.refresh)
        if not args.wait:
            return queued, 0
        jobs = [api.wait(job_id, timeout=args.wait) for job_id in queued["jobs"]]
        return {"jobs": jobs}, int(any(job["status"] != "done" for job in jobs))
    raise ReachlyError("Unknown command.")


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        data, status = _execute(Reachly(), args)
        if data is not None:
            text = json.dumps(
                data, ensure_ascii=False, indent=None if args.compact else 2, allow_nan=False
            )
            sys.stdout.buffer.write((text + "\n").encode("utf-8"))
        return status
    except ReachlyError as error:
        print(str(error), file=sys.stderr)
    except OSError:
        print("Could not read or write the local file. Check the path and permissions.", file=sys.stderr)
    except KeyboardInterrupt:
        print("Stopped waiting. Any queued work continues on the server.", file=sys.stderr)
        return 130
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
