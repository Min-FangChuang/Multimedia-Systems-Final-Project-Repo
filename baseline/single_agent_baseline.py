from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
BASELINE_DIR = ROOT / "baseline"


BASELINE_SCHEMA = {
    "scenes": [
        {
            "scene_id": 1,
            "time_range": "string",
            "purpose": "string",
            "subtitle": "string",
            "narration": "string",
            "visual": "string",
        }
    ]
}


def build_prompt(args: argparse.Namespace) -> str:
    return f"""你是一個受控式影音規劃 agent。

請根據以下 user brief，產生一份完整的 60 秒短影片規劃。

user brief:
- project_title: {args.title}
- topic: {args.topic}
- target_audience: {", ".join(args.audience)}
- core_message: {args.message}
- tone: {args.tone}
- video_length_seconds: {args.length}

請依照指定 schema 輸出 JSON。

內容要求：
- 聚焦於資工系學習特色、資訊科技能力培養、理論與實務並重、專題實作、團隊合作、學生發展與新生招生形象。
- 可涵蓋程式設計、人工智慧、資料、系統、網路、影像處理、物聯網等資訊工程領域。
- 內容需簡潔、真實、不誇大。
- 不得虛構師資、設備、排名、錄取分數、招生名額、就業率、競賽成果、研究成果或其他未經證實資訊。
- 若資訊無法確認，請使用中性、保守描述。
- 使用清楚、正向、實務、grounded 的語氣。
- 各 scene 的時間加總需為 {args.length} 秒。
- 請只輸出合法 JSON，不要附加其他說明文字。

required_output_schema:
{json.dumps(BASELINE_SCHEMA, ensure_ascii=False, indent=2)}
"""


def run_hermes(prompt: str, model: str) -> str:
    cmd = ["hermes", "chat", "-Q"]
    if model and model != "default":
        cmd.extend(["-m", model])
    cmd.extend(["-q", prompt])

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=dict(os.environ),
    )

    if result.returncode != 0:
        stderr = result.stderr.strip() or "Unknown Hermes CLI error"
        raise RuntimeError(f"Hermes CLI failed: {stderr}")

    stdout = result.stdout.strip()
    if not stdout:
        raise RuntimeError("Hermes CLI returned empty output")
    return stdout


def try_extract_json(text: str) -> object:
    text = text.strip()
    if not text:
        raise ValueError("Empty response")

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    fenced = re.search(r"```(?:json)?\s*(\{.*\}|\[.*\])\s*```", text, re.DOTALL)
    if fenced:
        return json.loads(fenced.group(1))

    inline = re.search(r"(\{.*\}|\[.*\])", text, re.DOTALL)
    if inline:
        return json.loads(inline.group(1))

    raise ValueError("Response does not contain valid JSON")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a single-agent baseline with Hermes."
    )
    parser.add_argument(
        "--title",
        default="國立臺南大學資訊工程學系 60 秒形象宣傳影片",
        help="Project title",
    )
    parser.add_argument(
        "--topic",
        default="國立臺南大學資訊工程學系（NUTN CSIE）形象宣傳",
        help="Baseline topic",
    )
    parser.add_argument(
        "--audience",
        nargs="+",
        default=["高中生", "新生", "家長", "一般觀眾"],
        help="Target audience list",
    )
    parser.add_argument(
        "--message",
        default="展示國立臺南大學資訊工程學系結合理論與實作的學習特色，以及培養專業人才的系上價值",
        help="Core message",
    )
    parser.add_argument(
        "--tone",
        default="clear, positive, practical, truthful, grounded",
        help="Narrative tone",
    )
    parser.add_argument(
        "--length", type=int, default=60, help="Video length in seconds"
    )
    parser.add_argument("--model", default="default", help="Hermes model name")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    BASELINE_DIR.mkdir(parents=True, exist_ok=True)

    prompt = build_prompt(args)
    output = run_hermes(prompt, args.model)
    parsed_output = try_extract_json(output)

    output_path = BASELINE_DIR / "single_agent_output.json"

    output_path.write_text(
        json.dumps(parsed_output, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("Done.")
    print(f"Output: {output_path}")


if __name__ == "__main__":
    main()
