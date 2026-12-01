import argparse
import json
from pathlib import Path
from .extractor import InvalidModelOutput, OpenAIRefundModel, RefundExtractor
from .evaluation import evaluate, load_cases


def main() -> None:
    parser = argparse.ArgumentParser(description="LLM refund extraction (never approves refunds)")
    parser.add_argument("--message", help="One customer message")
    parser.add_argument("--eval", dest="eval_path", help="JSON evaluation case file")
    parser.add_argument("--output", help="Where to save evaluation results")
    parser.add_argument("--model", default="gpt-4.1-mini")
    args = parser.parse_args()
    if bool(args.message) == bool(args.eval_path):
        parser.error("Supply exactly one of --message or --eval")
    extractor = RefundExtractor(OpenAIRefundModel(args.model))
    if args.message:
        try:
            result = extractor.extract(args.message)
            print(result.model_dump_json(indent=2))
        except InvalidModelOutput as exc:
            parser.exit(1, f"Extraction failed: {exc}\n")
    else:
        report = evaluate(extractor, load_cases(args.eval_path))
        formatted = json.dumps(report, indent=2)
        if args.output:
            Path(args.output).write_text(formatted + "\n")
        print(formatted)


if __name__ == "__main__":
    main()
