"""Parse untrusted model responses into typed proposals or clarification requests."""
import re
import json
import os
import sys
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError
from .models import Clarification, Extraction, ExtractionEnvelope
from .prompts import RESPONSE_SCHEMA, SYSTEM_PROMPT


class InvalidModelOutput(ValueError):
    """A model response failed validation and must not reach the verifier."""


def normalize_live_output(raw: str) -> str:
    try:
        data = json.loads(raw)

        if not isinstance(data, dict):
            raise InvalidModelOutput("Expected a JSON object")

        if set(data) != {
            "status", "order_id", "amount", "unit", "question"
        }:
            raise InvalidModelOutput("Unexpected response fields")

        if data["status"] == "proposal":
            amount = data["amount"]
            unit = data["unit"]

            if not isinstance(amount, str):
                raise InvalidModelOutput("Invalid amount")

            if unit == "dollars":
                if not re.fullmatch(r"[0-9]+(\.[0-9]{1,2})?", amount):
                    raise InvalidModelOutput("Invalid dollar amount")

                dollars, _, fraction = amount.partition(".")
                cents = int(dollars) * 100
                cents += int(fraction.ljust(2, "0"))

            elif unit == "cents":
                if not re.fullmatch(r"[0-9]+", amount):
                    raise InvalidModelOutput("Invalid cents amount")

                cents = int(amount)

            else:
                raise InvalidModelOutput("Invalid currency unit")

            data["amount_cents"] = cents

        elif data["status"] == "clarification":
            if data["amount"] is not None or data["unit"] is not None:
                raise InvalidModelOutput("Invalid clarification")

            order_id = data["order_id"]
            if order_id is not None:
                if not isinstance(order_id, str) or not order_id.strip():
                    raise InvalidModelOutput("Invalid order ID")

            # A clarification is not a proposal. Drop the unused order ID.
            data["order_id"] = None
            data["amount_cents"] = None

        else:
            raise InvalidModelOutput("Unknown status")

        del data["amount"]
        del data["unit"]

        return json.dumps(data)

    except (ValueError, TypeError, KeyError) as exc:
        raise InvalidModelOutput("Invalid live extraction") from exc


def parse_model_output(raw: str | dict[str, Any]) -> Extraction:
    try:
        payload = json.loads(raw) if isinstance(raw, str) else raw
        if not isinstance(payload, dict):
            raise InvalidModelOutput("Model output must be an object")
        # The API's flat schema uses explicit nulls. Internal application models
        # are narrower: a proposal has no question; a clarification has no amount.
        allowed_keys = {"status", "order_id", "amount_cents", "question"}
        if set(payload) - allowed_keys:
            raise InvalidModelOutput("Unexpected response fields")
        if payload.get("status") == "proposal":
            if payload.get("question") is not None:
                raise InvalidModelOutput("Proposal cannot include a question")
            normalized = {"status": "proposal", "order_id": payload.get("order_id"),
                          "amount_cents": payload.get("amount_cents")}
        elif payload.get("status") == "clarification":
            if payload.get("order_id") is not None or payload.get("amount_cents") is not None:
                raise InvalidModelOutput("Clarification cannot include a proposal")
            normalized = {"status": "clarification", "question": payload.get("question")}
        else:
            raise InvalidModelOutput("Unknown status")
        return ExtractionEnvelope.model_validate({"result": normalized}, strict=True).result
    except (ValueError, TypeError, ValidationError) as exc:
        raise InvalidModelOutput(f"Invalid LLM extraction: {exc}") from exc


class RefundExtractor:
    """Calls a text-to-JSON model and validates its untrusted response.

    `generate` receives the customer's message and returns raw JSON text.
    Injecting this dependency enables deterministic tests without API calls.
    """
    def __init__(self, generate: Callable[[str], str]):
        self.generate = generate

    def extract(self, customer_message: str) -> Extraction:
        if not isinstance(customer_message, str) or not customer_message.strip():
            return Clarification(status="clarification", question="What would you like refunded?")
        if len(customer_message) > 10000:
            raise ValueError("Message too long")
        return parse_model_output(self.generate(customer_message))


class OpenAIRefundModel:
    """Callable live-model adapter; intentionally has no order-state access."""
    def __init__(self, model: str = "gpt-4.1-mini"):
        from openai import OpenAI
        self.client = OpenAI()  # Reads OPENAI_API_KEY from environment.
        self.model = model

    def __call__(self, customer_message: str) -> str:
        response = self.client.responses.create(
            model=self.model,
            instructions=SYSTEM_PROMPT,
            input=[{"role": "user", "content": customer_message}],
            text={"format": {"type": "json_schema", "name": "refund_extraction",
                             "strict": True, "schema": RESPONSE_SCHEMA}},
            store=False,
        )
        if getattr(response, "status", None) != "completed" or not response.output_text:
            raise InvalidModelOutput("Model did not return a completed JSON response")
        return normalize_live_output(response.output_text)


class TACCRefundModel:
    """Course LLM adapter; the only user payload is the customer message."""

    def __init__(self, model: str | None = None, client: Any = None):
        token = os.environ.get("TAPIS_JWT")
        if client is None and not token:
            raise ValueError("Set TAPIS_JWT to a current TACC token")
        if client is None:
            from openai import OpenAI
            client = OpenAI(
                api_key=token,
                base_url=os.environ.get("TACC_LLM_BASE_URL", "https://coe379llm.pods.tacc.tapis.io/v1"),
                timeout=30.0,
                max_retries=1,
            )
        self.client = client
        self.model = model or os.environ.get("TACC_LLM_MODEL", "Llama-4-Maverick-17B-128E-Instruct")

    def __call__(self, customer_message: str) -> str:
        # Retry malformed responses once, without changing the authorization policy.
        for attempt in range(2):
            prompt = SYSTEM_PROMPT
            if attempt:
                prompt += (
                    "\nThe previous response did not match the output contract. "
                    "Return one JSON object with exactly status, order_id, amount, "
                    "unit, and question. For clarification, order_id, amount, "
                    "and unit must all be JSON null. For a proposal, question "
                    "must be null and amount must be a numeric string. "
                    "Do not include Markdown or explanatory text."
                )
            response = self.client.chat.completions.create(
                model=self.model,
                temperature=0,
                max_tokens=300,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": customer_message},
                ],
            )
            raw = response.choices[0].message.content if response.choices else None
            try:
                if not raw:
                    raise InvalidModelOutput("Model returned no extraction")
                normalized = normalize_live_output(raw)
                # Validate the internal schema before deciding whether to retry.
                parse_model_output(normalized)
                return normalized
            except InvalidModelOutput as exc:
                if os.environ.get("REFUND_DEBUG_RAW") == "1":
                    print(f"Extraction attempt {attempt + 1} failed: {exc}", file=sys.stderr)
                    if exc.__cause__ is not None:
                        print(f"Cause: {exc.__cause__}", file=sys.stderr)
                    print(f"Raw model response: {raw!r}", file=sys.stderr)
                if attempt:
                    raise
        raise InvalidModelOutput("Model did not return a valid extraction")
