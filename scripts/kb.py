"""Build a knowledge base for retrieval (RAG) and check the search quality.

Usage:
  python scripts/kb.py build              Write build/knowledge-base/chunks.jsonl.
  python scripts/kb.py search "question"  Show the chunks that the search returns.
  python scripts/kb.py check              Check the search with the reference questions,
                                          and write build/knowledge-base/report.md.

The search runs on the local machine and needs no API key. The first run downloads
the embedding model (80 MB) to .cache/.
"""
import hashlib
import json
import math
import re
import subprocess
import sys
import tarfile
import urllib.request
from collections import Counter

import numpy as np
import onnxruntime
import yaml
from markdown.extensions.toc import slugify
from snowballstemmer import stemmer
from tokenizers import Tokenizer, Truncation

import samd
from samd import ROOT

OUT = ROOT / "build" / "knowledge-base"
QUESTIONS = ROOT / "knowledge-base" / "questions.yaml"
TOP = 5  # An agent reads this many chunks for each question.
# all-MiniLM-L6-v2 (Apache 2.0) in the ONNX build that Chroma publishes.
MODEL_URL = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"
MODEL_SHA256 = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"
MODEL_DIR = ROOT / ".cache" / "all-MiniLM-L6-v2"
MODEL_TOKENS = 256  # The model ignores the text after this length. BM25 reads all of it.
PAGES = ["index", "development-plan", "risk-management-plan", "checks"]
RECORD_ID = re.compile(r"\b(SYS|SRS|RISK|ITEM|SOUP|TC)-[0-9]{3}\b")
LINK_FIELDS = {"SYS": "requirements", "SRS": "requirements", "RISK": "risks",
               "ITEM": "software_items", "SOUP": "soup", "TC": "test_cases"}


def commit():
    """Return the commit of the documents. '-dirty' marks changes without a commit."""
    result = subprocess.run(["git", "describe", "--always", "--dirty", "--abbrev=40", "--exclude=*"],
                            cwd=ROOT, capture_output=True, text=True)
    return result.stdout.strip() or "unknown"


# Chunks

def chunk(id, type, title, text, source, page, links=(), clause=None):
    found = {m.group(0) for m in RECORD_ID.finditer(text)} | set(links)
    grouped = {field: [] for field in LINK_FIELDS.values()}
    for ref in sorted(found - {id}):
        grouped[LINK_FIELDS[ref.split("-")[0]]].append(ref)
    return {"id": id, "type": type, "title": title, "text": text.strip(), "source": source,
            "page": page, "clause": clause, "links": grouped}


def record_chunks(data):
    """Make one chunk for each record. Linked records add their text or title."""
    systems, requirements, tests, risks, items, soup = (data[name] for name in samd.RECORDS)
    text_of = {r["id"]: r["text"] for r in systems + requirements}

    for s in systems:
        refs = [r["id"] for r in requirements if s["id"] in r["traces_to"]]
        yield chunk(s["id"], "system-requirement", f"{s['id']} System requirement",
                    f"{s['text']}\nSoftware requirements: {', '.join(refs)}.",
                    "data/system-requirements.yaml", "generated/srs/#system-requirements")
    for r in requirements:
        used = [k["id"] for k in risks if r["id"] in [c["requirement"] for c in k["controls"]]]
        lines = [r["text"], f"Source: {', '.join(r['traces_to'])}."]
        lines += [f"Software item: {i['id']} {i['name']}." for i in items if r["id"] in i["implements"]]
        lines += [f"Test case: {t['id']} {t['title']}." for t in tests if r["id"] in t["verifies"]]
        if used:
            lines.append(f"Controls the risk: {', '.join(used)}.")
        yield chunk(r["id"], "software-requirement", f"{r['id']} Software requirement ({r['type']})",
                    "\n".join(lines), "data/software-requirements.yaml",
                    "generated/srs/#software-requirements")
    for k in risks:
        level = lambda v: f"severity S{v['severity']}, probability P{v['probability']}"
        lines = [f"Hazard: {k['hazard']}.", f"Sequence of events: {k['sequence']}",
                 f"Hazardous situation: {k['hazardous_situation']}", f"Harm: {k['harm']}.",
                 f"Software item: {k['software_item']}.",
                 f"Initial risk: {level(k['initial'])}. Residual risk: {level(k['residual'])}."]
        lines += [f"Control ({c['type']}) {c['requirement']}: {text_of[c['requirement']]}"
                  for c in k["controls"]]
        yield chunk(k["id"], "risk", f"{k['id']} {k['hazard']}", "\n".join(lines),
                    "data/risks.yaml", "generated/risks/#risk-analysis")
    for i in items:
        lines = [i["purpose"], f"Safety class: {i['safety_class']}.",
                 f"Implements: {', '.join(i['implements'])}."]
        lines += [f"Interface to {n['to']}: {n['description']}" for n in i.get("interfaces", [])]
        if "segregation" in i:
            lines.append(f"Segregation: {i['segregation']}")
        yield chunk(i["id"], "software-item", f"{i['id']} {i['name']}", "\n".join(lines),
                    "data/software-items.yaml", "generated/architecture/#software-items",
                    i.get("soup", []))
    for s in soup:
        users = [i["id"] for i in items if s["id"] in i.get("soup", [])]
        yield chunk(s["id"], "soup", f"{s['id']} {s['name']} {s['version']}",
                    f"{s['name']}, version {s['version']}, from {s['manufacturer']}.\n"
                    f"{s['requirements']}\nEnvironment: {s['environment']}\n"
                    f"Used by: {', '.join(users)}.",
                    "data/soup.yaml", "generated/architecture/#soup")
    for t in tests:
        lines = [f"Expected result: {t['expected']}"]
        lines += [f"Verifies {ref}: {text_of[ref]}" for ref in t["verifies"]]
        yield chunk(t["id"], "test-case", f"{t['id']} {t['title']}", "\n".join(lines),
                    "data/test-cases.yaml", "generated/traceability/#test-cases")


def resolve(openapi, node):
    while "$ref" in node:
        target = openapi
        for key in node["$ref"].removeprefix("#/").split("/"):
            target = target[key]
        node = target
    return node


def api_chunks(data):
    """Make one chunk for each API operation, with its request fields and responses."""
    openapi = data["openapi"]
    for name, op in samd.operations(openapi):
        lines = [f"{name}. {op['summary']}. {op['description']}"]
        if "requestBody" in op:
            schema = resolve(openapi, op["requestBody"]["content"]["application/json"]["schema"])
            for field, spec in schema["properties"].items():
                details = [f"{key} {spec[key]}" for key in ("const", "minimum", "maximum", "default")
                           if key in spec]
                if field in schema.get("required", []):
                    details.insert(0, "required")
                lines.append(f"Request field `{field}` ({', '.join(details)}): {spec['description']}")
        for code, response in op["responses"].items():
            lines.append(f"Response {code}: {resolve(openapi, response)['description']}")
        lines.append(f"Implements: {', '.join(op['x-requirements'])}.")
        yield chunk(f"API-{op['operationId']}", "api-operation", f"API {name}: {op['summary']}",
                    "\n".join(lines), "openapi/openapi.yaml", "api/")


def plain(markdown):
    """Remove comments and link targets, which have no meaning outside of the page."""
    text = re.sub(r"<!--.*?-->", "", markdown, flags=re.DOTALL)
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)


def page_chunks(data):
    """Make one chunk for each level 2 section of the written pages."""
    for name in PAGES:
        text = plain((ROOT / "docs" / f"{name}.md").read_text("utf-8"))
        rule = data["policy"]["plans"].get(f"{name}.md", {})
        clauses = {title: f"{rule['standard']}, {number}"
                   for number, title in rule.get("sections", {}).items()}
        head, intro = text.split("\n## ")[0].strip().removeprefix("# ").split("\n", 1)
        path = "" if name == "index" else f"{name}/"
        yield chunk(f"DOC-{name}", "page", head, intro, f"docs/{name}.md", path)
        for title, body in samd.sections(text).items():
            anchor = slugify(title, "-")
            yield chunk(f"DOC-{name}-{anchor}", "page", f"{head}: {title}", body,
                        f"docs/{name}.md", f"{path}#{anchor}", clause=clauses.get(title))
    risk_page = samd.sections(samd.render(data)["risks.md"])
    for title in ("Severity scale", "Probability scale", "Acceptability matrix"):
        anchor = slugify(title, "-")
        yield chunk(f"DOC-risks-{anchor}", "page", f"Risk table: {title}", risk_page[title],
                    "data/policy.yaml", f"generated/risks/#{anchor}")


def build(data, version):
    chunks = [*record_chunks(data), *api_chunks(data), *page_chunks(data)]
    for item in chunks:
        # An index can skip the chunks whose hash did not change.
        content = json.dumps(item, sort_keys=True, ensure_ascii=False)
        item["hash"] = hashlib.sha256(content.encode()).hexdigest()[:16]
        item["version"] = version
    return chunks


# Search

STOP_WORDS = set("""a an and are as at be been being but by can could did do does for from had has
have he her his how i if in into is it its me my no not of on one or our she so than that the their
them then there these they this those to under until was we were what when where which who whose why
will with would you your""".split())
STEMMER = stemmer("english")
WORD = re.compile(r"[a-z]+-[0-9]{3}\b|[a-z]+|[0-9]+(?:\.[0-9]+)*")


def words(text):
    found = WORD.findall(text.lower())
    return STEMMER.stemWords([w for w in found if w not in STOP_WORDS])


def terminology(product):
    """Map the words of a question to the words of the documents.

    The Vale rule for terms supplies most pairs, such as 'doctor' and 'clinician'.
    """
    swap = samd.read_yaml(ROOT / "styles" / "SaMD" / "Terms.yml")["swap"]
    swap = {**swap, "(?:the|this|your) product": product}
    return [(re.compile(rf"\b(?:{term})\b", re.IGNORECASE), preferred)
            for term, preferred in swap.items()]


class Embedder:
    def __init__(self):
        if not (MODEL_DIR / "onnx" / "model.onnx").exists():
            self.download()
        self.tokenizer = Tokenizer.from_file(str(MODEL_DIR / "onnx" / "tokenizer.json")).compile()
        self.session = onnxruntime.InferenceSession(
            str(MODEL_DIR / "onnx" / "model.onnx"), providers=["CPUExecutionProvider"])

    @staticmethod
    def download():
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        archive = MODEL_DIR / "onnx.tar.gz"
        urllib.request.urlretrieve(MODEL_URL, archive)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != MODEL_SHA256:
            archive.unlink()
            raise RuntimeError(f"{MODEL_URL} does not have the expected SHA-256 hash")
        with tarfile.open(archive) as tar:
            for name in ("onnx/tokenizer.json", "onnx/model.onnx"):
                tar.extract(name, MODEL_DIR, filter="data")
        archive.unlink()

    def __call__(self, text):
        ids = self.tokenizer.encode(
            text, padding=None, truncation=Truncation(max_length=MODEL_TOKENS)).ids
        ids = np.array([ids], dtype=np.int64)
        output = self.session.run(None, {"input_ids": ids, "attention_mask": np.ones_like(ids),
                                         "token_type_ids": np.zeros_like(ids)})[0]
        vector = output[0].mean(axis=0)
        return vector / np.linalg.norm(vector)


class Index:
    """Rank chunks by words (BM25) and by meaning (vectors), and combine both rankings."""

    def __init__(self, chunks, product, embed, k1=1.2, b=0.75):
        self.chunks = {c["id"]: c for c in chunks}
        self.embed = embed
        self.terms = terminology(product)
        texts = {c["id"]: f"{c['title']}\n{c['text']}" for c in chunks}
        self.vectors = {id: embed(text) for id, text in texts.items()}

        counts = {id: Counter(words(text)) for id, text in texts.items()}
        average = sum(c.total() for c in counts.values()) / len(counts)
        frequency = Counter(word for count in counts.values() for word in count)
        self.weights = {}
        for id, count in counts.items():
            norm = k1 * (1 - b + b * count.total() / average)
            self.weights[id] = {
                word: math.log(1 + (len(counts) - frequency[word] + 0.5) / (frequency[word] + 0.5))
                * n * (k1 + 1) / (n + norm) for word, n in count.items()}

    def translate(self, question):
        for pattern, preferred in self.terms:
            question = pattern.sub(preferred, question)
        return question

    def unknown_words(self, question):
        """Return the words of the question that occur in no chunk, as the user wrote them."""
        known = {word for weights in self.weights.values() for word in weights}
        found = WORD.findall(self.translate(question).lower())
        return list(dict.fromkeys(w for w in found if words(w) and not known & set(words(w))))

    def rankings(self, question):
        """Return the chunk IDs for each method, best first."""
        question = self.translate(question)
        asked, vector = set(words(question)), self.embed(question)
        by_words = {id: sum(w.get(word, 0) for word in asked) for id, w in self.weights.items()}
        by_meaning = {id: float(v @ vector) for id, v in self.vectors.items()}

        def order(scores):
            return sorted((id for id in scores if scores[id] > 0), key=lambda id: (-scores[id], id))

        result = {"BM25": order(by_words), "Vectors": order(by_meaning)}
        # Reciprocal rank fusion. 60 is the constant from the original paper.
        fused = Counter()
        for ranking in result.values():
            for place, id in enumerate(ranking, start=1):
                fused[id] += 1 / (60 + place)
        return {**result, "Combined": order(fused)}

    def search(self, question, top=TOP):
        return [self.chunks[id] for id in self.rankings(question)["Combined"][:top]]


# Quality check

def question_errors(questions, chunks):
    """Check that the reference answers still match the documents."""
    errors = samd.schema_errors("questions", questions)
    if errors:
        return errors
    by_id = {c["id"]: c for c in chunks}
    listed = [q["id"] for q in questions]
    errors += [f"[id] {id} is used more than once in questions"
               for id in sorted({id for id in listed if listed.count(id) > 1})]
    for q in questions:
        for source in q["sources"]:
            if source not in by_id:
                errors.append(f"[source] {q['id']} refers to unknown chunk {source}")
                continue
            text = f"{by_id[source]['title']}\n{by_id[source]['text']}".lower()
            errors += [f"[fact] {q['id']}: \"{fact}\" is not in {source}. "
                       "Update the reference answer or the document."
                       for fact in q["facts"] if fact.lower() not in text]
    return errors


def evaluate(questions, index):
    """Return the place of the first correct source for each question and method."""
    places = []
    for q in questions:
        rankings = index.rankings(q["question"])
        places.append({method: min((ranking.index(s) + 1 for s in q["sources"] if s in ranking),
                                   default=None) for method, ranking in rankings.items()})
    return places


def search_errors(questions, places):
    return [f"[search] {q['id']} \"{q['question']}\": no source in the first {TOP} results "
            f"(place {place['Combined'] or 'none'})"
            for q, place in zip(questions, places)
            if not place["Combined"] or place["Combined"] > TOP]


def report(questions, places, version):
    rows = []
    for method in places[0]:
        found = [p[method] for p in places]
        hits = sum(1 for place in found if place and place <= TOP)
        rank = sum(1 / place for place in found if place) / len(found)
        rows.append([method, f"{hits} of {len(found)}", f"{rank:.2f}"])
    return "\n".join([
        "# Search quality\n",
        f"Documents: `{version}`. A question passes if a correct source is in the first {TOP} "
        "results of the combined search.\n",
        samd.table(["Method", f"Found in the first {TOP}", "Mean reciprocal rank"], rows),
        samd.table(["Question", "Audience", "Text", *places[0]],
                   [[q["id"], q["audience"], q["question"], *(p or "None" for p in place.values())]
                    for q, place in zip(questions, places)]),
    ])


def main(argv):
    if argv[1:] not in (["build"], ["check"]) and not (len(argv) == 3 and argv[1] == "search"):
        print(__doc__)
        return 2
    try:
        data, questions = samd.load(), samd.read_yaml(QUESTIONS)
    except yaml.YAMLError as error:
        print(f"[yaml] {error}")
        return 1
    errors = samd.validate(data)  # The chunks need valid records.
    if errors:
        print("\n".join(errors))
        return 1
    version = commit()
    chunks = build(data, version)

    if argv[1] == "search":
        for item in Index(chunks, data["policy"]["product"], Embedder()).search(argv[2]):
            print(f"{item['title']}\n  {item['source']}, {item['id']}\n  {item['text'].splitlines()[0]}\n")
        return 0

    OUT.mkdir(parents=True, exist_ok=True)
    if argv[1] == "build":
        lines = [json.dumps(item, ensure_ascii=False) for item in chunks]
        (OUT / "chunks.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"{len(chunks)} chunks written to {(OUT / 'chunks.jsonl').relative_to(ROOT)}")
        return 0

    errors = question_errors(questions, chunks)
    if not errors:
        places = evaluate(questions, Index(chunks, data["policy"]["product"], Embedder()))
        text = report(questions, places, version)
        (OUT / "report.md").write_text(text, encoding="utf-8")
        print(text)
        errors = search_errors(questions, places)
    print("\n".join(errors) if errors else "All reference questions passed.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
