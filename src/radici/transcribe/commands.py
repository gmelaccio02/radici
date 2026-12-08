"""CLI registration for transcription preparation, checking, reconciliation and evaluation."""
from __future__ import annotations

import argparse
import json

from .check import check_register, render_report
from .eval import evaluate_register, render_eval_report
from .prepare import prepare
from .reconcile import reconcile


def _prepare(args: argparse.Namespace) -> int:
    print(prepare(args.register, args.profile, args.lang, args.batches, args.overlap))
    return 0


def _check(args: argparse.Namespace) -> int:
    report = check_register(args.register, args.dir, args.profile)
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render_report(report))
    return 1 if report["errors"] else 0


def _reconcile(args: argparse.Namespace) -> int:
    report = reconcile(args.register, args.reading_a, args.reading_b, args.output)
    print(f"Reconciled {len(report['disagreements'])} disagreements into {args.output}")
    return 0


def _eval(args: argparse.Namespace) -> int:
    report = evaluate_register(args.register, args.gold, args.dir)
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render_eval_report(report))
    return 0


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register ``radici transcribe`` subcommands."""
    parser = subparsers.add_parser("transcribe", help="prepare, check, reconcile, and evaluate transcriptions")
    sub = parser.add_subparsers(dest="transcribe_command", required=True)

    prepare_parser = sub.add_parser("prepare", help="write a bounded agent task")
    prepare_parser.add_argument("register")
    prepare_parser.add_argument("--profile", required=True)
    prepare_parser.add_argument("--lang", default="it")
    prepare_parser.add_argument("--batches", type=int, default=1)
    prepare_parser.add_argument("--overlap", type=int, default=1, help="read-only overlap images between batches")
    prepare_parser.set_defaults(func=_prepare)

    check_parser = sub.add_parser("check", help="validate JSON and record sequence")
    check_parser.add_argument("register")
    check_parser.add_argument("--dir", default="transcriptions")
    check_parser.add_argument("--profile")
    check_parser.add_argument("--json", action="store_true")
    check_parser.set_defaults(func=_check)

    reconcile_parser = sub.add_parser("reconcile", help="reconcile two independent readings")
    reconcile_parser.add_argument("register")
    reconcile_parser.add_argument("reading_a")
    reconcile_parser.add_argument("reading_b")
    reconcile_parser.add_argument("-o", "--output", required=True)
    reconcile_parser.set_defaults(func=_reconcile)

    eval_parser = sub.add_parser("eval", help="evaluate transcriptions against human-verified gold references")
    eval_parser.add_argument("register")
    eval_parser.add_argument("--gold", required=True, help="directory of gold transcription JSON files")
    eval_parser.add_argument("--dir", default="transcriptions", help="directory of predicted transcriptions")
    eval_parser.add_argument("--json", action="store_true")
    eval_parser.set_defaults(func=_eval)
