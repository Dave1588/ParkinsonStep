"""Ask the caregiver agent from the command line.

    python -m src.agent "這週凍結了幾次？"
    python -m src.agent --demo          # the five demo questions
    python -m src.agent --report        # write this week's report (Markdown + PDF) to reports/

Offline (keyword rules) unless GEMINI_API_KEY is set in the environment or in .env. Without a simulated
freezing log in data/events.db, one is generated first (python -m src.agent.simulate).
"""

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

from src.agent.agent import DEMO_QUESTIONS, CaregiverAgent
from src.agent.fog_log import EVENTS_DB, load_log, save_log, simulate_log
from src.agent.llm import make_llm
from src.agent.tools import Toolbox

ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = ROOT / "reports"


def build_agent(db: Path = EVENTS_DB, out_dir: Path = REPORTS_DIR) -> CaregiverAgent:
    """The agent over the stored log (simulated first if there is none), with the adapter .env selects."""
    load_dotenv(ROOT / ".env")
    log = load_log(db)
    if log.empty:
        log = simulate_log()
        save_log(log, db)
        print(f"（{db} 沒有照護紀錄，已先產生 4 週模擬資料。）", file=sys.stderr)
    return CaregiverAgent(Toolbox(log, out_dir=out_dir), make_llm())


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # the Windows console code page cannot print every citation
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="ParkinsonStep 照護者 Agent")
    parser.add_argument("question", nargs="?", help="要問的問題")
    parser.add_argument("--demo", action="store_true", help="依序回答 5 個示範問題")
    parser.add_argument("--report", action="store_true", help="產生本週週報")
    args = parser.parse_args(argv)
    questions = (DEMO_QUESTIONS if args.demo else ["幫我產生這週的週報"] if args.report
                 else [args.question] if args.question else None)
    if not questions:
        parser.error("請給一個問題，或使用 --demo／--report")
    agent = build_agent()
    for question in questions:
        answer = agent.ask(question)
        tools = "、".join(c.name for c in answer.tool_calls)
        print(f"## 問：{question}\n（{answer.mode} 模式；工具：{tools}）\n\n{answer.text}\n")


if __name__ == "__main__":
    main()
