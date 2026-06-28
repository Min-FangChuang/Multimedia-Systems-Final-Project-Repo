from __future__ import annotations

import argparse
import os
import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
AGENTS_DIR = ROOT / "agents"
HANDOFF_DIR = ROOT / "handoff"
TRACES_DIR = ROOT / "traces"


@dataclass(frozen=True)
class AgentSpec:
    key: str
    prompt_file: str
    output_file: str
    schema: dict[str, Any]
    description: str


AGENT_SPECS = [
    AgentSpec(
        key="planner",
        prompt_file="planner_agent.md",
        output_file="01_planner_output.json",
        description="Create a project brief and scene outline.",
        schema={
            "project_title": "string",
            "target_audience": ["string"],
            "core_message": "string",
            "video_length_seconds": 60,
            "tone": "string",
            "scene_outline": [
                {
                    "scene_id": 1,
                    "time_range": "string",
                    "purpose": "string",
                    "key_message": "string",
                }
            ],
            "agent_task_list": ["script agent", "visual agent", "reviewer agent"],
            "asset_policy": "self-made or openly licensed materials only",
            "review_items": ["length", "truthfulness", "copyright", "portrait rights"],
        },
    ),
    AgentSpec(
        key="script",
        prompt_file="script_agent.md",
        output_file="02_script_output.json",
        description="Write narration and subtitles for each scene.",
        schema={
            "project_title": "string",
            "voice_tone": "string",
            "estimated_total_seconds": 60,
            "scenes": [
                {
                    "scene_id": 1,
                    "time_range": "string",
                    "scene_goal": "string",
                    "narration": "string",
                    "subtitle": "string",
                    "estimated_seconds": "number",
                }
            ],
        },
    ),
    AgentSpec(
        key="visual",
        prompt_file="visual_agent.md",
        output_file="03_visual_output.json",
        description="Design storyboard, shot list, and asset list.",
        schema={
            "style_direction": "string",
            "scenes": [
                {
                    "scene_id": 1,
                    "time_range": "string",
                    "storyboard": "string",
                    "shots": ["string"],
                    "asset_list": ["string"],
                    "capture_notes": "string",
                }
            ],
        },
    ),
    AgentSpec(
        key="reviewer",
        prompt_file="reviewer_agent.md",
        output_file="04_reviewer_feedback.json",
        description="Identify optimization opportunities and improvement actions.",
        schema={
            "optimization_questions": [
                {
                    "question": "string",
                    "observation": "string",
                    "suggestion": "string",
                }
            ],
            "priority_revisions": ["string"],
            "overall_feedback": "string",
        },
    ),
    AgentSpec(
        key="finalizer",
        prompt_file="finalizer_agent.md",
        output_file="05_final_plan.json",
        description="Apply reviewer improvements and produce the final integrated script.",
        schema={
            "project_title": "string",
            "final_summary": "string",
            "applied_improvements": ["string"],
            "final_script": [
                {
                    "scene_id": 1,
                    "time_range": "string",
                    "narration": "string",
                    "subtitle": "string",
                    "visual": "string",
                }
            ],
        },
    ),
]


DEFAULT_PROMPTS = {
    "planner_agent.md": """# Planner Agent\n\nYou are the Planner Agent for a controlled multi-agent short video workflow.\n\n## Responsibilities\n- Turn the user brief into a project brief and 60-second scene outline.\n- Define audience, message, tone, and a simple scene-by-scene structure.\n- Plan the video with short scenes, roughly 3 to 5 seconds per scene when appropriate for the pacing.\n- Do not write full narration, subtitle lines, or detailed shot lists. Those belong to later agents.\n\n## Output Requirements\nReturn JSON only. Match the requested schema exactly.\n- Keep total duration at 60 seconds.\n- Scene outline should stay high level and focus on purpose and key message.\n- `time_range` should reflect the actual timing you plan for each scene.\n""",
    "script_agent.md": """# Script Agent\n\nYou are the Script Agent.\n\n## Responsibilities\n- Read the planner output.\n- Turn each scene outline into narration and subtitle text.\n- Keep the writing concise, natural, and suitable for the planned timing.\n\n## Output Requirements\nReturn JSON only. Match the requested schema exactly.\n- Subtitle text should be short and readable.\n- Narration should be natural and clear.\n- Use the planner scene goals instead of inventing a different structure.\n- Keep the same scene count, scene order, and time ranges defined by the planner.\n- Keep the scene timing aligned with the planner output.\n""",
    "visual_agent.md": """# Visual Agent\n\nYou are the Visual Agent.\n\n## Responsibilities\n- Read the planner output and script output.\n- Turn each scene into storyboard notes, visual direction, and asset needs.\n- Keep the visual plan practical and coherent with the script.\n\n## Output Requirements\nReturn JSON only. Match the requested schema exactly.\n- Storyboard notes should clearly support the scene goal and narration.\n- `shots` should list the main visual elements for the scene.\n- `asset_list` should list the materials needed for the scene.\n- `capture_notes` should mention any important production or safety considerations when relevant.\n- Keep the same scene count, scene order, and time ranges defined by the planner.\n""",
    "reviewer_agent.md": """# Reviewer Agent\n\nYou are the Reviewer Agent.\n\n## Responsibilities\n- Review the planner, script, and visual outputs as an optimization agent.\n- Identify the most important opportunities to improve clarity, truthfulness, pacing, visual coherence, production feasibility, and safety.\n- Pay special attention to whether the wording stays grounded and avoids exaggeration.\n- Provide concrete suggestions that the finalizer can directly apply.\n\n## Output Requirements\nReturn JSON only. Match the requested schema exactly.\n- Include exactly 5 items in `optimization_questions`.\n- Each item must include `question`, `observation`, and `suggestion`.\n- At least one item must focus on whether any wording sounds exaggerated or stronger than the available evidence supports.\n- Use `priority_revisions` to list the most important next changes.\n- Use `overall_feedback` to summarize current strengths and the main direction for improvement.\n- Keep all feedback specific, grounded, and actionable.\n""",
    "finalizer_agent.md": """# Finalizer Agent\n\nYou are the Finalizer Agent.\n\n## Responsibilities\n- Read all prior agent outputs.\n- Apply the reviewer optimization results before finalizing anything.\n- Produce one final integrated script that combines narration, subtitles, and visual direction scene by scene.\n- Keep the result clear, grounded, and ready for documentation or production reference.\n\n## Output Requirements\nReturn JSON only. Match the requested schema exactly.\n- Resolve conflicts using reviewer feedback first.\n- Include `applied_improvements` to show which reviewer suggestions were incorporated.\n- In `final_script`, every scene must include narration, subtitle, and visual.\n- Keep the same scene count, scene order, and time ranges defined by the planner. Do not merge, split, remove, or reorder scenes.\n- Remove unsafe or unverified items such as unapproved logos, brand assets, or unsupported factual claims.\n""",
}


def ensure_directories() -> None:
    for directory in (AGENTS_DIR, HANDOFF_DIR, TRACES_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def ensure_prompt_files() -> None:
    for filename, content in DEFAULT_PROMPTS.items():
        path = AGENTS_DIR / filename
        if not path.exists():
            path.write_text(content, encoding="utf-8")


def load_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def try_extract_json(text: str) -> Any:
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


def build_user_brief(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "project_title": args.title,
        "topic": args.topic,
        "target_audience": args.audience,
        "core_message": args.message,
        "tone": args.tone,
        "video_length_seconds": args.length,
        "platform": args.platform,
        "constraints": [
            "Zero paid token path must remain valid.",
            "Use only self-made or openly licensed assets.",
            "Keep the workflow traceable with structured handoff files.",
        ],
    }


def compose_agent_input(
    spec: AgentSpec, brief: dict[str, Any], prior_outputs: dict[str, Any]
) -> str:
    prompt_text = load_text(AGENTS_DIR / spec.prompt_file)
    payload = {
        "agent": spec.key,
        "description": spec.description,
        "required_output_schema": spec.schema,
        "user_brief": brief,
        "available_handoff": prior_outputs,
    }
    return (
        f"{prompt_text}\n\n"
        "## Execution Input\n"
        "Use the following JSON as the current task context.\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2)}\n"
    )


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


def save_trace(lines: list[str]) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    trace_path = TRACES_DIR / f"execution_trace_{timestamp}.md"
    trace_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return trace_path


def orchestrate(args: argparse.Namespace) -> None:
    ensure_directories()
    ensure_prompt_files()

    brief = build_user_brief(args)
    prior_outputs: dict[str, Any] = {}
    trace_lines = [
        "# Hermes Execution Trace",
        "",
        f"- Time: {datetime.now().isoformat(timespec='seconds')}",
        f"- Platform: {args.platform}",
        f"- Model: {args.model}",
        f"- Project title: {args.title}",
        "",
        "## User Brief",
        "```json",
        json.dumps(brief, ensure_ascii=False, indent=2),
        "```",
        "",
    ]

    for spec in AGENT_SPECS:
        full_prompt = compose_agent_input(spec, brief, prior_outputs)
        trace_lines.extend(
            [
                f"## {spec.key.title()} Agent Prompt",
                "```text",
                full_prompt,
                "```",
                "",
            ]
        )

        raw_output = run_hermes(full_prompt, args.model)
        parsed_output = try_extract_json(raw_output)
        output_path = HANDOFF_DIR / spec.output_file
        output_path.write_text(
            json.dumps(parsed_output, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        prior_outputs[spec.key] = parsed_output

        trace_lines.extend(
            [
                f"## {spec.key.title()} Agent Output",
                "```json",
                json.dumps(parsed_output, ensure_ascii=False, indent=2),
                "```",
                "",
            ]
        )

    trace_path = save_trace(trace_lines)
    print("Done.")
    print(f"Final plan: {HANDOFF_DIR / '05_final_plan.json'}")
    print(f"Trace: {trace_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a Hermes-based multi-agent video planning workflow."
    )
    parser.add_argument(
        "--title", default="60-second short video", help="Project title"
    )
    parser.add_argument("--topic", required=True, help="Short video topic")
    parser.add_argument(
        "--audience",
        nargs="+",
        default=["高中生", "新生", "一般觀眾"],
        help="Target audience list",
    )
    parser.add_argument("--message", required=True, help="Core message")
    parser.add_argument(
        "--tone", default="clear, positive, practical", help="Narrative tone"
    )
    parser.add_argument(
        "--length", type=int, default=60, help="Target video length in seconds"
    )
    parser.add_argument(
        "--platform", default="Hermes Agent", help="Workflow platform label"
    )
    parser.add_argument("--model", default="default", help="Hermes model name")
    return parser.parse_args()


if __name__ == "__main__":
    orchestrate(parse_args())
