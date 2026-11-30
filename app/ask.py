"""第1回: 素のLLMに質問するスクリプト。

使い方:
    uv run python -m app.ask "LoRAとは何ですか？"
    uv run python -m app.ask            # 質問を省略すると、講座に固有の質問をする
    uv run python -m app.ask --chat     # 会話履歴を保ったまま続けて質問する
    uv run python -m app.ask --chat-messages "LoRAとは何ですか？" "それとQLoRAの違いは？"
    AIE_MODEL=gemini-3.5-flash AIE_TEMPERATURE=0 uv run python -m app.ask --time "LoRAとは何ですか？"

デフォルトはツールも会話履歴も持たない「素の」呼び出し。
`--chat` / `--chat-messages` を付けたときだけ、直前までのやり取りを渡して続けて質問できる。
講座に固有のことを聞くと、「分からない」と答えるか、一般論でもっともらしく答える
（講座の実際とは違う）ことを確かめよう。
（第3回で、用語集を検索できるエージェントにして改善する）
"""

from __future__ import annotations

import argparse
import os
import time

from google import genai
from google.genai import errors
from google.genai import types

from app.config import MODEL, api_error_message, get_api_key

# 講座に固有の質問。正しい答えは data/glossary.json の homework-levels にある
DEFAULT_QUESTION = "AIE2026の講座の宿題にある「3レベル」とは何ですか？"


def _env_temperature() -> float | None:
    raw = os.getenv("AIE_TEMPERATURE")
    if raw is None or raw == "":
        return None
    return float(raw)


def build_config(temperature: float | None = None) -> types.GenerateContentConfig | None:
    """temperature が指定されていれば GenerateContentConfig を返す。"""
    value = temperature if temperature is not None else _env_temperature()
    if value is None:
        return None
    return types.GenerateContentConfig(temperature=value)


def print_usage(response, elapsed: float | None = None) -> None:
    """response.usage_metadata から入力・出力トークン数を表示する。"""
    usage = getattr(response, "usage_metadata", None)
    inp = getattr(usage, "prompt_token_count", None) if usage else None
    out = getattr(usage, "candidates_token_count", None) if usage else None
    print(f"[tokens] 入力 {inp} / 出力 {out}")
    if elapsed is not None:
        print(f"[time] {elapsed:.2f} s")


def _effective_temperature(temperature: float | None) -> float | None:
    return temperature if temperature is not None else _env_temperature()


def ask(
    question: str,
    *,
    temperature: float | None = None,
    show_time: bool = False,
) -> str:
    client = genai.Client(api_key=get_api_key())
    started = time.perf_counter()
    response = client.models.generate_content(
        model=MODEL,
        contents=question,
        config=build_config(temperature),
    )
    elapsed = time.perf_counter() - started
    print_usage(response, elapsed if show_time else None)
    return response.text


def _print_header(temperature: float | None) -> None:
    print(f"[model] {MODEL}")
    temp = _effective_temperature(temperature)
    if temp is not None:
        print(f"[temperature] {temp}")


def _send_chat_message(chat, question: str, show_time: bool) -> str:
    started = time.perf_counter()
    response = chat.send_message(question)
    elapsed = time.perf_counter() - started
    text = response.text
    print(text)
    print()
    print_usage(response, elapsed if show_time else None)
    return text


def run_chat_messages(
    questions: list[str],
    *,
    temperature: float | None = None,
    show_time: bool = False,
) -> None:
    """会話履歴を保ったまま、質問を順に送る（非対話。動作確認や宿題の記録用）。"""
    client = genai.Client(api_key=get_api_key())
    chat = client.chats.create(model=MODEL, config=build_config(temperature))
    _print_header(temperature)
    for i, question in enumerate(questions, start=1):
        print(f"\n[質問 {i}] {question}\n")
        try:
            _send_chat_message(chat, question, show_time)
        except errors.APIError as e:
            print(api_error_message(e.code, e.message))
            raise SystemExit(1)


def chat_loop(*, temperature: float | None = None, show_time: bool = False) -> None:
    """会話履歴を保ったまま、標準入力から続けて質問する。"""
    client = genai.Client(api_key=get_api_key())
    chat = client.chats.create(model=MODEL, config=build_config(temperature))
    _print_header(temperature)
    print("会話を始めます。空行または exit で終了します。")
    while True:
        try:
            question = input("\nあなた: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question == "" or question.lower() in {"exit", "quit", "q"}:
            break
        print()
        try:
            _send_chat_message(chat, question, show_time)
        except errors.APIError as e:
            print(api_error_message(e.code, e.message))
            raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="素のLLMに質問する")
    parser.add_argument("question", nargs="?", default=None)
    parser.add_argument(
        "--chat",
        action="store_true",
        help="会話履歴を保ったまま、続けて質問する（対話）",
    )
    parser.add_argument(
        "--chat-messages",
        nargs="+",
        metavar="QUESTION",
        help="会話履歴を保ったまま、指定した質問を順に送る",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=None,
        help="生成温度（未指定時は環境変数 AIE_TEMPERATURE、それも無ければ API 既定）",
    )
    parser.add_argument(
        "--time",
        action="store_true",
        help="応答時間を秒で表示する",
    )
    args = parser.parse_args()

    if args.chat and args.chat_messages:
        parser.error("--chat と --chat-messages は同時に指定できません")

    if args.chat:
        chat_loop(temperature=args.temperature, show_time=args.time)
        return

    if args.chat_messages:
        run_chat_messages(
            args.chat_messages,
            temperature=args.temperature,
            show_time=args.time,
        )
        return

    question = args.question if args.question is not None else DEFAULT_QUESTION
    _print_header(args.temperature)
    print(f"[質問] {question}\n")
    try:
        print(ask(question, temperature=args.temperature, show_time=args.time))
    except errors.APIError as e:
        print(api_error_message(e.code, e.message))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
