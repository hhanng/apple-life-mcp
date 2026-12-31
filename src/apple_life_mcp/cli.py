"""Command-line interface for apple-life-mcp (`mcp`, `doctor`, `configure-clients`)."""

from __future__ import annotations

import argparse
import json
import sys

from apple_life_mcp import __version__
from apple_life_mcp.clients import configure_clients
from apple_life_mcp.doctor import run_doctor
from apple_life_mcp.server import build_mcp_server


def _cmd_mcp(_args: argparse.Namespace) -> int:
    mcp = build_mcp_server()
    mcp.run(transport="stdio")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    report = run_doctor()
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"apple-life-mcp v{__version__} — macOS Doctor")
        print(f"Platform: {report['platform']}\n")
        for check in report["checks"]:
            status = "PASS" if check["ok"] else "FAIL"
            detail = check.get("detail") or check.get("error", "")
            print(f"  [{status}] {check['service']}: {detail}")
            if not check["ok"] and check.get("fix"):
                print(f"         Fix: {check['fix']}")
        print("")
        print("Status:", "ALL CHECKS PASSED" if report["ok"] else "SOME CHECKS NEED ATTENTION")
    return 0 if report["ok"] else 1


def _cmd_configure_clients(args: argparse.Namespace) -> int:
    results = configure_clients(force_all=args.all)
    if args.json:
        print(json.dumps({"results": results}, indent=2, ensure_ascii=False))
    else:
        print("Configuring MCP clients for apple-life-mcp:\n")
        for r in results:
            if r["configured"]:
                print(f"  [OK]   {r['client']:<15} -> {r['path']}")
            elif r.get("reason") == "not_detected":
                print(f"  [SKIP] {r['client']:<15} (not detected: {r['path']})")
            else:
                print(f"  [ERR]  {r['client']:<15} -> {r.get('error', 'unknown error')}")
    return 0 if all(r["configured"] or r.get("reason") == "not_detected" for r in results) else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="apple-life-mcp",
        description="Local macOS MCP server for Apple Calendar, Reminders, Notes, Mail, and Shortcuts.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_mcp = sub.add_parser("mcp", help="Run the stdio MCP server")
    p_mcp.set_defaults(func=_cmd_mcp)

    p_doc = sub.add_parser("doctor", help="Verify macOS Automation permissions and Shortcuts CLI")
    p_doc.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    p_doc.set_defaults(func=_cmd_doctor)

    p_cfg = sub.add_parser(
        "configure-clients",
        help="Register apple-life-mcp into Antigravity, Claude Desktop, Claude Code, and Codex",
    )
    p_cfg.add_argument(
        "--all",
        action="store_true",
        help="Create missing config files for all supported clients even if not detected",
    )
    p_cfg.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    p_cfg.set_defaults(func=_cmd_configure_clients)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    rc = args.func(args)
    sys.exit(rc)


if __name__ == "__main__":
    main()
