"""Check the full catalog and representative rankings against a previous checkout."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys


def module(checkout, name):
    path = Path(checkout) / "upstream/ui-ux-pro-max/scripts/core.py"
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def same(a, b, label):
    if a != b:
        raise ValueError(f"Mismatch: {label}")


def main(before, after):
    ref, new = module(before, "ref_core"), module(after, "new_core")
    digest = hashlib.sha256()
    count = queries = 0
    same(ref.CSV_CONFIG, new.CSV_CONFIG, "domain configuration")
    same(ref.STACK_CONFIG, new.STACK_CONFIG, "stack configuration")
    for kind, configs in (("domain", ref.CSV_CONFIG), ("stack", ref.STACK_CONFIG)):
        for name, config in configs.items():
            data = ref._load_csv(ref.DATA_DIR / config["file"])
            same(data, new._load_csv(new.DATA_DIR / config["file"]), name)
            # Compare every searchable row, including multilingual keywords.
            fields = ref._STACK_COLS["search_cols"] if kind == "stack" else config["search_cols"]
            docs = [" ".join(str(row.get(k, "")) for k in fields) for row in data]
            a, b = ref.BM25(), new.BM25()
            a.fit(docs)
            b.fit(docs)
            same(a.corpus, b.corpus, f"{name} normalized tokens")
            same(a.idf, b.idf, f"{name} term weights")
            count += len(docs)
            probes = ["dark-mode colour nav", "focus action", "rtl accessibility",
                      "data 数据", "qzhwupkkbzqp", "loading loading state"]
            for idx in (0, len(docs)//2, len(docs)-1):
                probes.append(" ".join(docs[idx].split()[:6]))
            for q in probes:
                ranked = json.dumps(a.score(q))
                same(ranked, json.dumps(b.score(q)), f"{name} scores {q}")
                args = (q, name, 3)
                if kind == "domain":
                    old_result = ref.search(*args, diagnostics=True)
                    new_result = new.search(*args, diagnostics=True)
                else:
                    old_result = ref.search_stack(*args, diagnostics=True)
                    new_result = new.search_stack(*args, diagnostics=True)
                same(old_result, new_result, f"{name} results {q}")
                digest.update(ranked.encode())
                queries += 1
    print(json.dumps(dict(domains=len(ref.CSV_CONFIG), stacks=len(ref.STACK_CONFIG),
                          rows=count, queries=queries, scores_sha256=digest.hexdigest())))


if __name__ == "__main__":
    main(*sys.argv[1:])
