import os
import json
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import ValidationError

from sentinals.schemas import HttpProbeArgs, SentinelAuditReport
from sentinals.tools.http_probe import load_sentinel_config, execute_http_probe

load_dotenv()


def run_sentinel_audit(endpoint_spec: str, config_path: str = "configs/sentinel.yaml") -> SentinelAuditReport:
    config = load_sentinel_config(config_path)
    guardrails = config["guardrails"]
    max_steps = int(guardrails["max_steps"])
    max_tokens = int(guardrails["max_tokens_per_run"])

    client = OpenAI(
        base_url="https://api.sarvam.ai/v2",
        api_key=os.environ["SARVAM_API_KEY"],
    )
    model_id = os.getenv("SENTINALS_MODEL", "sarvam-105b")

    rules_text = "\n".join(
        f"- [{r['id']}]: {r['description']}" for r in config.get("business_rules", [])
    )

    system_instruction = f"""
You are Sentinals, an adversarial QA & business-logic verification agent.
Your job is to test the target API endpoint against the company's business rules.

BUSINESS RULES TO VERIFY:
{rules_text}

INSTRUCTIONS:
1. Do NOT waste steps on generic happy-path tests alone. Design targeted parameter mutations to violate each business rule above (e.g., boundary quantities, invalid/expired coupons, zero/negative values).
2. Call `probe_endpoint` one test case at a time and inspect the HTTP status code and response body.
3. Once you have tested all business rules (or have enough evidence), stop calling tools and summarize what you found.
""".strip()

    tools = [
        {
            "type": "function",
            "function": {
                "name": "probe_endpoint",
                "description": "Send a parameterized HTTP probe to test a specific business rule or edge case.",
                "parameters": HttpProbeArgs.model_json_schema(),
            },
        }
    ]

    messages: list[dict] = [
        {"role": "system", "content": system_instruction},
        {"role": "user", "content": f"Audit this endpoint specification:\n{endpoint_spec}"},
    ]

    total_tokens = 0
    probes_executed = 0

    print(f"\n[Sentinals] Starting audit against {config['target']['base_url']} (Model: {model_id})")

    # --- PHASE 1: BOUNDED REASON -> ACT -> OBSERVE LOOP ---
    for step in range(1, max_steps + 1):
        if total_tokens >= max_tokens:
            print(f"[Sentinals] Token budget reached ({total_tokens}/{max_tokens}). Stopping probes.")
            break

        response = client.chat.completions.create(
            model=model_id,
            messages=messages,
            tools=tools,
            temperature=0.1,
            max_tokens=1024,
            extra_body={"reasoning_effort": None},  # Saves credits by disabling thinking tokens
        )

        if response.usage:
            total_tokens += response.usage.total_tokens or 0

        choice = response.choices[0]
        msg = choice.message
        messages.append(msg.model_dump(exclude_none=True))

        if not msg.tool_calls:
            print(f"[Sentinals] Step {step}: Agent finished probing (Total tokens: {total_tokens}).")
            break

        for tc in msg.tool_calls:
            raw_args = tc.function.arguments
            print(f"[Sentinals] Step {step} -> Calling {tc.function.name}({raw_args})")
            try:
                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                validated_args = HttpProbeArgs.model_validate(parsed_args)
                observation = execute_http_probe(validated_args, config)
                probes_executed += 1
            except (json.JSONDecodeError, ValidationError) as exc:
                observation = {
                    "error": "INVALID_TOOL_ARGUMENTS",
                    "detail": str(exc),
                }

            print(f"[Sentinals] Step {step} <- Observed status={observation.get('status_code', observation.get('error'))}")
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps({"result": observation}),
            })

    # --- PHASE 2: STRUCTURED AUDIT REPORT ---
    schema_json = json.dumps(SentinelAuditReport.model_json_schema())
    messages.append({
        "role": "user",
        "content": (
            f"Compile the final SentinelAuditReport JSON for '{config['project_name']}'. "
            f"Set total_probes_executed to {probes_executed}. Only report rules that were actually violated.\n"
            f"Respond ONLY with valid JSON matching this schema:\n{schema_json}"
        ),
    })

    final_response = client.chat.completions.create(
        model=model_id,
        messages=messages,
        temperature=0.0,
        max_tokens=1500,
        response_format={"type": "json_object"},
        extra_body={"reasoning_effort": None},
    )

    if final_response.usage:
        total_tokens += final_response.usage.total_tokens or 0

    report = SentinelAuditReport.model_validate_json(final_response.choices[0].message.content)
    print(f"\n[Sentinals] Total tokens used: {total_tokens}")
    print("\n=== FINAL SENTINALS AUDIT REPORT ===")
    print(json.dumps(report.model_dump(), indent=2))
    return report


if __name__ == "__main__":
    sample_spec = """
    Endpoint: POST /orders
    Request JSON: {"item_id": "string", "quantity": "integer", "coupon_code": "string | null"}
    Responses: 200 OK (order created), 422 Unprocessable Entity (validation/rule failure)
    """
    run_sentinel_audit(sample_spec)