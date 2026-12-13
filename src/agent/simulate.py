"""Write four simulated weeks of freezes to data/events.db: python -m src.agent.simulate [--end YYYY-MM-DD]."""

import argparse
from datetime import date

from src.agent.fog_log import DAYS, EVENTS_DB, SEED, save_log, simulate_log


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end", type=date.fromisoformat, default=date.today(), help="last day (default today)")
    parser.add_argument("--days", type=int, default=DAYS)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args(argv)
    log = simulate_log(args.end, days=args.days, seed=args.seed)
    save_log(log, EVENTS_DB)
    first, last = log["occurred_at"].min(), log["occurred_at"].max()
    print(f"模擬照護紀錄：{len(log)} 次凍結，{first:%Y-%m-%d} – {last:%Y-%m-%d} → {EVENTS_DB}（fog_log 表）")


if __name__ == "__main__":
    main()
