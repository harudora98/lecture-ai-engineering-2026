from __future__ import annotations

import sys
import time
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def log(*args, **kwargs) -> None:
    print(*args, **kwargs, flush=True)

from dataclasses import dataclass

from google import genai
from google.genai import errors
from google.genai import types

from app.config import api_error_message, get_api_key

DEFAULT_MODEL = "gemini-3.5-flash-lite"
COURSE_QUESTION = "AIE2026の講座の宿題にある「3レベル」とは何ですか？"
GENERAL_QUESTION = "LoRAとは何ですか？"
TAG_QUESTION = "AIE2026の講座で使う「lecNN-start タグ」とは何ですか？"
LEC2_QUESTION = "AIE2026の第2回では何を学びますか？"

# レート制限に当たりにくくする待ち時間（秒）
PAUSE = 8
RETRY_WAIT = 60


@dataclass
class RunResult:
    phase: str
    model: str
    temperature: float | None
    question: str
    text: str
    input_tokens: int | None
    output_tokens: int | None
    seconds: float
    error: str | None = None


def generate(client: genai.Client, model: str, question: str, temperature: float | None) -> RunResult:
    config = None if temperature is None else types.GenerateContentConfig(temperature=temperature)
    started = time.perf_counter()
    try:
        response = client.models.generate_content(model=model, contents=question, config=config)
        elapsed = time.perf_counter() - started
        usage = getattr(response, "usage_metadata", None)
        return RunResult(
            phase="",
            model=model,
            temperature=temperature,
            question=question,
            text=(response.text or "").strip(),
            input_tokens=getattr(usage, "prompt_token_count", None) if usage else None,
            output_tokens=getattr(usage, "candidates_token_count", None) if usage else None,
            seconds=elapsed,
        )
    except errors.APIError as e:
        elapsed = time.perf_counter() - started
        return RunResult(
            phase="",
            model=model,
            temperature=temperature,
            question=question,
            text="",
            input_tokens=None,
            output_tokens=None,
            seconds=elapsed,
            error=api_error_message(e.code, e.message),
        )


def run_with_retry(client: genai.Client, model: str, question: str, temperature: float | None) -> RunResult:
    result = generate(client, model, question, temperature)
    if result.error and "レート制限" in (result.error or ""):
        log(f"  (429: {RETRY_WAIT}秒待って再試行)")
        time.sleep(RETRY_WAIT)
        result = generate(client, model, question, temperature)
    return result


def report(result: RunResult) -> None:
    temp = "default" if result.temperature is None else str(result.temperature)
    log(f"\n===== {result.phase} | model={result.model} | temp={temp} =====")
    log(f"[質問] {result.question}")
    if result.error:
        log(f"[error] {result.error}")
        log(f"[time] {result.seconds:.2f} s")
        return
    log(result.text)
    log(f"[tokens] 入力 {result.input_tokens} / 出力 {result.output_tokens}")
    log(f"[time] {result.seconds:.2f} s")


def main() -> None:
    client = genai.Client(api_key=get_api_key())
    results: list[RunResult] = []

    # 演習: 一般的な質問と、講座に固有の質問
    exercise = [
        ("exercise", DEFAULT_MODEL, None, GENERAL_QUESTION),
        ("exercise", DEFAULT_MODEL, None, COURSE_QUESTION),
        ("exercise", DEFAULT_MODEL, None, TAG_QUESTION),
        ("exercise", DEFAULT_MODEL, None, LEC2_QUESTION),
    ]

    # 基礎: 同じ質問を temperature 0 / 1.0 / 2.0 で 3 回ずつ
    basic: list[tuple[str, str, float | None, str]] = []
    for temp in (0.0, 1.0, 2.0):
        for i in range(1, 4):
            basic.append((f"basic-t{temp}-r{i}", DEFAULT_MODEL, temp, COURSE_QUESTION))

    # 発展: 複数モデル × 2種類の質問
    models = [
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-3.1-flash-lite-preview",
    ]
    advanced: list[tuple[str, str, float | None, str]] = []
    for model in models:
        for label, question in (("general", GENERAL_QUESTION), ("course", COURSE_QUESTION)):
            advanced.append((f"advanced-{label}", model, 0.0, question))

    jobs = exercise + basic + advanced
    for i, (phase, model, temp, question) in enumerate(jobs, start=1):
        log(f"\n({i}/{len(jobs)}) {phase} {model} temp={temp}")
        result = run_with_retry(client, model, question, temp)
        result.phase = phase
        report(result)
        results.append(result)
        if i < len(jobs):
            time.sleep(PAUSE)

    # まとめ（本文は answer.md 用に短縮せず、数値だけ一覧する）
    log("\n\n========== SUMMARY ==========")
    log("phase\tmodel\ttemp\tinput\toutput\tseconds\terror\tquestion")
    for r in results:
        temp = "" if r.temperature is None else r.temperature
        err = (r.error or "").replace("\t", " ")
        log(
            f"{r.phase}\t{r.model}\t{temp}\t{r.input_tokens}\t{r.output_tokens}\t{r.seconds:.2f}\t{err}\t{r.question}"
        )


if __name__ == "__main__":
    main()
