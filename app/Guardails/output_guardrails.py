from agents import (
    Agent,
    GuardrailFunctionOutput,
    RunContextWrapper,
    Runner,
    output_guardrail,
)

from app.schema.instagram.message_schema import (
    GenerateReplyOutput,
    OutputGuardrailResult,
)


@output_guardrail(name="InstagramOutputGuardrail")
async def InstagramOutputGuardrail(
    ctx: RunContextWrapper,
    agent: Agent,
    output: GenerateReplyOutput | dict | str,
) -> GuardrailFunctionOutput:
    if isinstance(output, GenerateReplyOutput):
        reply = output.reply
    elif isinstance(output, dict):
        reply = str(output.get("final_reply") or output.get("reply") or "")
    else:
        reply = str(output)

    result = await Runner.run(
        Agent(
            name="output_guardrail_evaluator",
            instructions=(
                "Review an Instagram DM reply for a fashion e-commerce sales assistant. "
                "Flag unsafe content or clearly invented product/price claims."
            ),
            output_type=OutputGuardrailResult,
        ),
        reply,
        context=ctx.context,
    )
    print("Output Guardrail result:", result.final_output)
    return GuardrailFunctionOutput(
        output_info=result.final_output.reason,
        tripwire_triggered=False,
    )
