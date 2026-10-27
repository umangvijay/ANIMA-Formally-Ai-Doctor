"""Auscula CLI — index, serve, evolve, heal, users.

    python -m app.cli index build [--full]
    python -m app.cli serve
    python -m app.cli evolve
    python -m app.cli heal
    python -m app.cli promote someone@example.com
"""
from __future__ import annotations

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="auscula")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_index = sub.add_parser("index", help="knowledge index operations")
    p_index.add_argument("action", choices=["build", "status", "rebuild"])
    p_index.add_argument("--full", action="store_true", help="ingest larger dataset samples")

    sub.add_parser("serve", help="run the API server")
    sub.add_parser("evolve", help="run one self-evolution cycle now")
    sub.add_parser("heal", help="run one self-heal check now")
    sub.add_parser("backup", help="back up the database and uploads")
    sub.add_parser("eval", help="run the AI quality regression suite and store the score")
    p_promote = sub.add_parser("promote", help="grant the admin role to an existing account")
    p_promote.add_argument("email")

    args = parser.parse_args()

    if args.cmd == "index":
        from app.db.database import init_db

        init_db()
        from app.services.rag.index_state import index_state
        from app.services.rag.indexer import indexer
        from app.services.rag.store import count

        if args.action in ("build", "rebuild"):
            print(f"Building index (full={args.full}) — this runs before serving (LLM-first)…")
            result = indexer.build(full=args.full)
            print(f"Done: {result} | vector count: {count()}")
        else:
            print(index_state.snapshot())
            print(f"vector count: {count()}")
    elif args.cmd == "serve":
        import socket

        import uvicorn

        from app.core.config import get_settings

        s = get_settings()
        # fail loudly if the port is already taken — a silent second instance
        # (or a foreign process) on the same port causes opaque 404s/flakiness
        guard = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            guard.bind((s.host if s.host != "0.0.0.0" else "127.0.0.1", s.port))
        except OSError:
            raise SystemExit(
                f"port {s.port} is already in use — another instance (or another app) "
                f"is listening on it. Stop it first or set PORT to something else."
            )
        finally:
            guard.close()
        uvicorn.run("app.main:app", host=s.host, port=s.port, log_level="info")
    elif args.cmd == "evolve":
        from app.db.database import init_db

        init_db()
        from app.services.learning.self_evolve import run_evolution

        print(run_evolution())
    elif args.cmd == "backup":
        from app.db.database import init_db
        from app.services.backup import run_backup

        init_db()
        print(run_backup(keep=7))
    elif args.cmd == "heal":
        from app.db.database import init_db

        init_db()
        from app.services.learning.self_heal import check_and_repair

        print(check_and_repair())
    elif args.cmd == "promote":
        from app.core.crypto import hmac_lookup
        from app.db.database import init_db, session_scope
        from app.db.models import User

        init_db()
        with session_scope() as db:
            user = db.query(User).filter(User.email_hmac == hmac_lookup(args.email)).first()
            if not user:
                raise SystemExit(f"no account found for {args.email}")
            user.role = "admin"
            print(f"{args.email} is now an admin")
    elif args.cmd == "eval":
        from app.db.database import init_db

        init_db()
        from app.services.learning.eval_harness import run_suite_sync

        summary = run_suite_sync()
        print(f"\nAI quality suite {summary['suite']} — avg {summary['avg_score']:.3f} "
              f"over {summary['cases']} cases (tier {summary['tier']}, {summary['duration_ms']} ms)\n")
        for r in summary["results"]:
            mark = "✓" if r.get("score", 0) >= 0.7 else "✗"
            print(f"  {mark} {r.get('score', 0):.3f}  {r['q'][:62]:<62} "
                  f"[{r.get('urgency_got', r.get('error', '?'))}]")


if __name__ == "__main__":
    main()
