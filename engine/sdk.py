"""Scoped Reachly HTTP client. No owner sessions, settings or delivery operations."""

from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import ssl
import time
from collections import Counter
from collections.abc import Sequence
from functools import cache
from typing import Any, Literal, TypedDict, get_args
from urllib.parse import urlsplit

import httpx
from pydantic import TypeAdapter, ValidationError

RecordKind = Literal["lead", "search", "draft", "jobs", "campaign", "signal", "usage"]
Operation = Literal["research", "enrich", "verify", "draft"]
Source = Literal["sample", "workspace", "urls", "wikidata", "brave", "searxng"]
ExportKind = Literal["leads", "signals", "usage"]
type Data = dict[str, Any]


class Health(TypedDict):
    version: str
    status: str
    worker: bool


class Scope(TypedDict):
    id: str
    demo: bool
    scope: Literal["read", "prepare"]


class Job(TypedDict):
    id: str
    action: str
    status: str
    progress: int
    attempts: int
    created: int
    updated: int
    due: int
    error: str
    result: dict[str, Any]


class Page(TypedDict):
    items: list[dict[str, Any]]
    matched: int
    offset: int


class Added(TypedDict):
    lead: dict[str, Any]
    added: bool


class Saved(TypedDict):
    ids: list[str]
    added: int


class Queued(TypedDict):
    job: str


class BatchQueued(TypedDict):
    jobs: list[str]


class Imported(Saved):
    duplicates: int


class Summary(TypedDict):
    prospects: int
    researched: int
    verification: dict[str, int]
    stages: dict[str, int]
    campaign_status: dict[str, int]
    input_tokens: int
    output_tokens: int
    known_cost_usd: float
    unpriced_records: int
    estimated_token_records: int


_RESPONSES = {
    "/api/health": Health,
    "/api/scope": Scope,
    "/api/jobs/{identifier}": Job,
    "/api/records/{kind}": list[dict[str, Any]],
    "/api/leads": Added,
    "/api/discover": Queued,
    "/api/discover/{identifier}/save": Saved,
    "/api/run/{action}": BatchQueued,
}

DEFAULT_URL = "http://127.0.0.1:7788"
TERMINAL = {"done", "failed", "skipped", "uncertain"}
MAX_RESPONSE = 24 * 1024 * 1024
_FIELDS = {
    "name",
    "domain",
    "contact",
    "role",
    "email",
    "industry",
    "location",
    "country",
    "employees",
    "tags",
    "description",
    "services",
    "positioning",
    "source",
}
_READ = {
    "/api/health",
    "/api/scope",
    "/api/records/{kind}",
    "/api/jobs/{identifier}",
    "/api/export/{kind}.csv",
}
_PREPARE = {"/api/leads", "/api/discover", "/api/discover/{identifier}/save", "/api/run/{action}"}
_PUBLIC = {"/api/health", "/api/openapi.json"}
_READ_ROUTE = re.compile(
    r"/api/(?:scope|jobs/[0-9a-f]{24}|records/(?:lead|search|draft|jobs|campaign|signal|usage)|"
    r"export/(?:leads|signals|usage)\.csv)"
)
_PREPARE_ROUTE = re.compile(
    r"/api/(?:leads|discover|discover/[0-9a-f]{24}/save|run/(?:research|enrich|verify|draft))"
)


class ReachlyError(RuntimeError):
    """Client or service error with a stable, credential-free message."""

    def __init__(self, message: str, *, status: int | None = None):
        super().__init__(message)
        self.status = status


@cache
def _adapter(schema: Any) -> TypeAdapter:
    return TypeAdapter(schema)


def _validate[T](schema: type[T], data: Data) -> T:
    try:
        return _adapter(schema).validate_python(data, strict=True)
    except ValidationError:
        raise ReachlyError("Check that the Reachly client and server versions are compatible.") from None


def _origin(value: str) -> tuple[str, str]:
    message = "Set REACHLY_URL to an HTTPS origin or a local HTTP loopback origin, without a path."
    try:
        if not re.fullmatch(r"[a-z]+://[a-zA-Z0-9\[\].:-]+/?", value):
            raise ValueError
        url = urlsplit(value)
        if not url.hostname or url.port == 0 or url.netloc.endswith(":"):
            raise ValueError
        if url.scheme != "https" and not (
            url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1")
        ):
            raise ValueError
        host = url.netloc.lower()
        expected = f"[{url.hostname}]" if ":" in url.hostname else url.hostname
        if url.port:
            expected += f":{url.port}"
        if expected != host:
            raise ValueError
        destination = host
        if url.scheme == "http" and url.hostname == "localhost":
            # Do not depend on DNS to keep an unencrypted connection on loopback.
            destination = host.replace("localhost", "127.0.0.1", 1)
        return f"{url.scheme}://{destination}", host
    except (ValueError, TypeError):
        raise ReachlyError(message) from None


def _id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{24}", value):
        raise ReachlyError("Use the 24-character ID returned by Reachly.")
    return value


@cache
def _trusted_tls() -> ssl.SSLContext:
    # Loading the root bundle once avoids repeating certificate I/O for every CSV row.
    context = httpx.create_ssl_context(trust_env=False)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def _http_error(code: int) -> ReachlyError:
    # Raw server messages can include untrusted prospect data or credentials.
    hint = {
        400: "Check the selection, required fields and provider setup in Reachly.",
        401: "Check REACHLY_TOKEN. The key may be missing, expired or revoked.",
        403: "This operation requires a key with the appropriate scope.",
        404: "That item or endpoint does not exist in this workspace.",
        409: "Workspace state changed. Read the record before trying again.",
        413: "Reduce the request size.",
        421: "Use the exact Reachly origin configured on the server.",
        422: "Check the fields against the Reachly schema.",
        429: "Rate limit reached. Wait a minute before continuing.",
    }.get(code, "Redirects are disabled." if 300 <= code < 400 else "Check the Reachly service.")
    return ReachlyError(f"Reachly HTTP {code}. {hint}", status=code)


class Reachly:
    """Use environment defaults or pass a trusted server origin and API token explicitly."""

    def __init__(self, url: str | None = None, token: str | None = None, *, timeout: float = 20):
        self._origin, self._host = _origin(
            url if url is not None else os.getenv("REACHLY_URL", DEFAULT_URL)
        )
        self._token = token if token is not None else os.getenv("REACHLY_TOKEN", "")
        if not 0 < timeout <= 120:
            raise ReachlyError("Use an HTTP timeout between 0 and 120 seconds.")
        self._timeout = timeout

    def _request(
        self,
        path: str,
        payload: Data | None = None,
        *,
        public: bool = False,
        download: bool = False,
        timeout: float | None = None,
    ) -> bytes:
        if public:
            allowed = path in _PUBLIC and payload is None
        else:
            allowed = (_READ_ROUTE if payload is None else _PREPARE_ROUTE).fullmatch(path)
        if not allowed:
            raise ReachlyError("Invalid API path.")
        headers = {
            "Host": self._host,
            "X-Reachly": "1",
            "Accept": "text/csv" if download else "application/json",
            "Accept-Encoding": "identity",
        }
        if not public:
            if not re.fullmatch(r"rl_[A-Za-z0-9_-]{24,128}", self._token):
                raise ReachlyError("Set REACHLY_TOKEN to a scoped key created in Reachly.")
            headers["Authorization"] = "Bearer " + self._token
        try:
            with httpx.stream(
                "GET" if payload is None else "POST",
                self._origin + path,
                json=payload,
                headers=headers,
                timeout=min(self._timeout, timeout) if timeout else self._timeout,
                verify=_trusted_tls(),
                trust_env=False,
                follow_redirects=False,
            ) as response:
                if not 200 <= response.status_code < 300:
                    raise _http_error(response.status_code)
                if response.headers.get("content-encoding", "identity").lower() != "identity":
                    raise ReachlyError("Configure the server to respect Accept-Encoding: identity.")
                if download and not response.headers.get("content-type", "").lower().startswith(
                    "text/csv"
                ):
                    raise ReachlyError("Expected a CSV export from Reachly.")
                parts = bytearray()
                for chunk in response.iter_bytes(chunk_size=65536):
                    if len(parts) + len(chunk) > MAX_RESPONSE:
                        raise ReachlyError("Response exceeds the 24 MiB client limit.")
                    parts.extend(chunk)
                return bytes(parts)
        except httpx.TimeoutException:
            raise ReachlyError(
                "The Reachly request timed out. Check recent jobs before repeating a write."
            ) from None
        except (httpx.HTTPError, httpx.InvalidURL, OSError):
            raise ReachlyError(
                "Could not connect to Reachly. Check REACHLY_URL, TLS and server health."
            ) from None
        except (ValueError, TypeError, OverflowError, RecursionError):
            raise ReachlyError("Check the request data and server address.") from None

    def _json(self, path: str, payload: Data | None = None, **options: Any) -> Data | list[Data]:
        try:
            result = json.loads(self._request(path, payload, **options))
        except (ValueError, RecursionError):
            raise ReachlyError("Expected a JSON response from Reachly.") from None
        if isinstance(result, dict) or (
            isinstance(result, list) and all(isinstance(item, dict) for item in result)
        ):
            return result
        raise ReachlyError("Unexpected response structure from Reachly.")

    def _object(self, path: str, payload: Data | None = None, **options: Any) -> Data:
        result = self._json(path, payload, **options)
        if not isinstance(result, dict):
            raise ReachlyError("Expected a JSON object from Reachly.")
        return result

    def health(self) -> Health:
        """Public service version and worker heartbeat. No token is sent."""
        return _validate(Health, self._object("/api/health", public=True))

    def scope(self) -> Scope:
        result = _validate(Scope, self._object("/api/scope"))
        _id(result["id"])
        return result

    def schema(self, *, read_only: bool = False) -> Data:
        """Project the public OpenAPI document onto the paths supported by this client."""
        spec = self._object("/api/openapi.json", public=True)
        paths = {}
        for path, ops in spec.get("paths", {}).items():
            method = "get" if path in _READ else "post" if path in _PREPARE and not read_only else None
            if method and method in ops:
                paths[path] = {method: ops[method]}
                operation = ops[method]
                success = operation.setdefault("responses", {}).setdefault(
                    "200", {"description": "Success"}
                )
                if path in _RESPONSES:
                    success["content"] = {
                        "application/json": {"schema": _adapter(_RESPONSES[path]).json_schema()}
                    }
                else:
                    success["content"] = {"text/csv": {"schema": {"type": "string", "format": "binary"}}}
                if path not in _PUBLIC:
                    operation["security"] = [{"ReachlyKey": []}]
                if method == "post":
                    operation.setdefault("parameters", []).append(
                        {
                            "in": "header",
                            "name": "X-Reachly",
                            "required": True,
                            "schema": {"type": "string", "const": "1"},
                        }
                    )
                for parameter in operation.get("parameters", []):
                    if parameter.get("in") != "path":
                        continue
                    rules = parameter.setdefault("schema", {})
                    if parameter["name"] == "identifier":
                        rules["pattern"] = "^[0-9a-f]{24}$"
                    elif parameter["name"] == "kind":
                        rules["enum"] = list(get_args(ExportKind if "export" in path else RecordKind))
                    elif parameter["name"] == "action":
                        rules["enum"] = list(get_args(Operation))
        schemas = spec.get("components", {}).get("schemas", {})
        linked: Data = {}

        def collect(obj: Any) -> None:
            if isinstance(obj, dict):
                name = str(obj.get("$ref", "")).removeprefix("#/components/schemas/")
                if name in schemas and name not in linked:
                    linked[name] = schemas[name]
                    collect(linked[name])
                for entry in obj.values():
                    collect(entry)
            if isinstance(obj, list):
                for entry in obj:
                    collect(entry)

        collect(paths)
        if "Lead" in linked:
            fields = linked["Lead"]["properties"]
            linked["Lead"]["properties"] = {
                key: value for key, value in fields.items() if key in _FIELDS
            }
        if "Selection" in linked:
            linked["Selection"]["properties"]["ids"].update(
                maxItems=30, description="Use exact company domains from the discovery result."
            )
        if "Batch" in linked:
            linked["Batch"]["properties"]["ids"]["items"]["pattern"] = "^[0-9a-f]{24}$"
        return {
            "openapi": spec.get("openapi"),
            "info": spec.get("info"),
            "paths": paths,
            "components": {
                "schemas": linked,
                "securitySchemes": {"ReachlyKey": {"type": "http", "scheme": "bearer"}},
            },
        }

    def records(self, kind: RecordKind) -> list[Data]:
        """Retrieve one allowed collection. Search and job history are bounded server-side."""
        if kind not in get_args(RecordKind):
            raise ReachlyError("Choose lead, search, draft, jobs, campaign, signal or usage.")
        result = self._json(f"/api/records/{kind}")
        if not isinstance(result, list):
            raise ReachlyError("Expected a Reachly record collection.")
        return result

    def page(
        self,
        kind: RecordKind,
        *,
        query: str = "",
        tag: str = "",
        lead_id: str = "",
        status: str = "",
        limit: int = 25,
        offset: int = 0,
    ) -> Page:
        """Filter one collection locally and return a bounded window plus its matched count."""
        if not 1 <= limit <= 100 or offset < 0:
            raise ReachlyError("Use a limit from 1 to 100 and a nonnegative offset.")
        if lead_id:
            _id(lead_id)
        rows = self.records(kind)
        if query:
            fields = ("name", "domain", "industry", "contact", "location", "country", "title", "subject")
            term = query.casefold()
            rows = [r for r in rows if any(term in str(r.get(k, "")).casefold() for k in fields)]
        if tag:
            rows = [r for r in rows if tag in r.get("tags", [])]
        if lead_id:
            rows = [r for r in rows if r.get("lead_id") == lead_id]
        if status:
            rows = [r for r in rows if r.get("status") == status]
        return {"items": rows[offset : offset + limit], "matched": len(rows), "offset": offset}

    def leads(self, query: str = "", *, tag: str = "", limit: int = 25, offset: int = 0) -> list[Data]:
        return self.page("lead", query=query, tag=tag, limit=limit, offset=offset)["items"]

    def get(self, kind: RecordKind, identifier: str) -> Data:
        _id(identifier)
        for item in self.records(kind):
            if item.get("id") == identifier:
                return item
        raise ReachlyError(
            "Record unavailable in this collection. Check the ID and history window.", status=404
        )

    def add_lead(self, name: str, domain: str, **fields: Any) -> Added:
        """Create or match one prospect. Duplicate records keep their existing fields."""
        if not fields.keys() <= _FIELDS:
            raise ReachlyError("Use only company and contact fields. Manage basis and stage in Reachly.")
        return _validate(Added, self._object("/api/leads", {"name": name, "domain": domain, **fields}))

    def import_csv(self, text: str, *, tag: str = "") -> Imported:
        """Validate a small UTF-8 CSV before posting each row through the prepare API."""
        from .crm import Lead

        if len(text) > 1_000_000:
            raise ReachlyError("Import at most one million characters at a time.")
        reader = csv.reader(io.StringIO(text.lstrip("\ufeff")), strict=True)
        rows = []
        try:
            labels = [value.strip().lower() for value in next(reader, [])]
            labels = ["name" if key == "company" else key for key in labels]
            if not {"name", "domain"} <= set(labels) or len(labels) != len(set(labels)):
                raise ReachlyError("Use distinct columns including name (or company) and domain.")
            if not set(labels) <= _FIELDS:
                raise ReachlyError(
                    "Remove unknown columns and owner-only fields such as basis and stage."
                )
            for number, values in enumerate(reader, 2):
                if not values:
                    continue
                if len(rows) >= 100:
                    raise ReachlyError("Import up to 100 rows at a time.")
                if len(values) != len(labels):
                    raise ReachlyError(f"Check the number of fields on CSV row {number}.")
                obj: Data = dict(zip(labels, values))
                for key in ("tags", "services"):
                    obj[key] = [part.strip() for part in obj.get(key, "").split("|") if part.strip()]
                if tag:
                    obj["tags"].append(tag)
                if not obj.get("employees"):
                    obj.pop("employees", None)
                obj["source"] = obj.get("source") or "CSV import"
                try:
                    rows.append(Lead.model_validate(obj).model_dump(include=_FIELDS))
                except ValidationError:
                    raise ReachlyError(f"Check the prospect data on CSV row {number}.") from None
        except csv.Error:
            raise ReachlyError("Check the quoting and length of the CSV fields.") from None
        if not rows:
            raise ReachlyError("Include at least one prospect row.")
        ids = []
        added = 0
        for row in rows:
            try:
                result = self.add_lead(**row)
            except ReachlyError as exc:
                confirmed = "1 confirmed row" if len(ids) == 1 else f"{len(ids)} confirmed rows"
                raise ReachlyError(
                    f"Import paused after {confirmed}. Check the next entry before retrying. {exc}",
                    status=exc.status,
                ) from None
            ids.append(result["lead"]["id"])
            added += int(result["added"])
        return {"ids": ids, "added": added, "duplicates": len(ids) - added}

    def discover(self, query: str, *, provider: Source | None = None, limit: int = 10) -> Queued:
        if provider is not None and provider not in get_args(Source):
            raise ReachlyError("Choose a supported discovery source.")
        if not 1 <= limit <= 30 or not 2 <= len(query.strip()) <= 2000:
            raise ReachlyError("Enter 2–2,000 query characters and a result limit from 1 to 30.")
        return _validate(
            Queued, self._object("/api/discover", {"query": query, "provider": provider, "limit": limit})
        )

    def save_results(self, search_id: str, domains: Sequence[str], *, tag: str = "") -> Saved:
        if isinstance(domains, str) or not 1 <= len(domains) <= 30:
            raise ReachlyError("Select 1–30 domains from a saved discovery result.")
        return _validate(
            Saved,
            self._object(f"/api/discover/{_id(search_id)}/save", {"ids": list(domains), "tag": tag}),
        )

    def run(
        self, action: Operation, lead_ids: Sequence[str], *, prompt: str = "", refresh: bool = False
    ) -> BatchQueued:
        if action not in get_args(Operation):
            raise ReachlyError("Choose research, enrich, verify or draft.")
        if isinstance(lead_ids, str) or not 1 <= len(lead_ids) <= 100:
            raise ReachlyError("Select 1–100 lead IDs.")
        if prompt and action != "draft":
            raise ReachlyError("Use a writing brief only with draft.")
        if refresh and action not in ("research", "enrich"):
            raise ReachlyError("Refresh applies to research and enrichment.")
        return _validate(
            BatchQueued,
            self._object(
                f"/api/run/{action}",
                {
                    "ids": list(dict.fromkeys(_id(value) for value in lead_ids)),
                    "prompt": prompt,
                    "refresh": refresh,
                },
            ),
        )

    def job(self, job_id: str) -> Job:
        return _validate(Job, self._object(f"/api/jobs/{_id(job_id)}"))

    def wait(self, job_id: str, *, timeout: float = 120) -> Job:
        """Return the terminal job, including failures. A timeout never cancels server work."""
        if not 0 < timeout <= 3600 or not math.isfinite(timeout):
            raise ReachlyError("Choose a wait timeout of 1–3,600 seconds.")
        deadline = time.monotonic() + timeout
        path = f"/api/jobs/{_id(job_id)}"
        interval = 0.5
        while (remaining := deadline - time.monotonic()) > 0:
            job = _validate(Job, self._object(path, timeout=remaining))
            if job["status"] in TERMINAL:
                return job
            time.sleep(max(0, min(deadline - time.monotonic(), interval)))
            interval = min(2.0, interval * 1.4)
        raise ReachlyError(f"Job {job_id} is still pending. Check its status again.")

    def export_csv(self, kind: ExportKind) -> bytes:
        """Download a CSV without exposing inbox contents or the workspace backup."""
        if kind not in get_args(ExportKind):
            raise ReachlyError("Choose leads, signals or usage.")
        return self._request(f"/api/export/{kind}.csv", download=True)

    def summary(self) -> Summary:
        leads = self.records("lead")
        campaigns = self.records("campaign")
        usage = self.records("usage")
        return {
            "prospects": len(leads),
            "researched": sum(bool(row.get("researched")) for row in leads),
            "verification": dict(Counter(row["verification"] for row in leads)),
            "stages": dict(Counter(row["stage"] for row in leads)),
            "campaign_status": dict(Counter(row["status"] for row in campaigns)),
            "input_tokens": sum(row.get("input_tokens") or 0 for row in usage),
            "output_tokens": sum(row.get("output_tokens") or 0 for row in usage),
            "known_cost_usd": round(sum(row.get("cost_usd") or 0 for row in usage), 9),
            "unpriced_records": sum(row.get("cost_usd") is None for row in usage),
            "estimated_token_records": sum(bool(row.get("estimated")) for row in usage),
        }
