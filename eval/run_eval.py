"""Score the assistant on 30 questions with known answers.

  python -m eval.run_eval --check-gold   run the reference queries only (free, no API key)
  python -m eval.run_eval                full run; needs Claude API credentials and costs money

A question counts as correct only if the assistant's query returns the same number of rows as the
reference and every reference value appears in the matching row (0.5% tolerance for figures).
Questions without a reference cannot be answered from the data: the correct reply is to say so.
"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from ecr import assistant, config


def same(a, b):
    try:
        a, b = float(a), float(b)
        return abs(a - b) <= max(0.005 * abs(a), 1e-6)
    except (TypeError, ValueError):
        return str(a)[:10].lower() == str(b)[:10].lower() if a is not None else b is None


def month_of(value):
    text = str(value).lower()
    names = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
             "november", "december"]
    if text in names:
        return names.index(text) + 1
    if len(text) >= 7 and text[4] == "-":
        return int(text[5:7])
    return value


def grade(item, result, gold):
    if item["gold"] is None:
        return not result["answerable"]
    if not result["answerable"] or len(result["rows"]) != len(gold):
        return False
    convert = month_of if item.get("any_month_format") else (lambda v: v)
    return all(all(any(same(g, convert(v)) for v in row) for g in gold_row)
               for gold_row, row in zip(gold, result["rows"]))


def one(item):
    gold = assistant.run_query(item["gold"])[1] if item["gold"] else None
    try:
        result = assistant.write_query(item["question"])
        return {"id": item["id"], "question": item["question"], "correct": grade(item, result, gold), "gold": gold,
                "sql": result["sql"], "rows": result["rows"][:30], "reason": result["reason"]}
    except Exception as exc:  # a crash is a wrong answer, not a reason to stop
        return {"id": item["id"], "question": item["question"], "correct": False, "error": str(exc)[:500]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-gold", action="store_true")
    args = parser.parse_args()
    items = json.loads((config.ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    if args.check_gold:
        for item in items:
            if item["gold"]:
                assistant.check(item["gold"], assistant.schema_text()[0])
                print(item["id"], item["question"], "->", assistant.run_query(item["gold"])[1][:4])
        return
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(one, items))
    correct = sum(r["correct"] for r in results)
    out = {"date": str(date.today()), "model": assistant.MODEL, "correct": correct, "total": len(results),
           "accuracy_pct": round(100 * correct / len(results), 1), "results": results}
    (config.ROOT / "eval" / "results.json").write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str),
                                                       encoding="utf-8")
    for r in results:
        if not r["correct"]:
            print("WRONG", r["id"], r["question"], r.get("error", ""))
    print(f"{correct} of {len(results)} correct ({out['accuracy_pct']}%)")


if __name__ == "__main__":
    main()
