from pathlib import Path
import subprocess
from truthy.annotations import Archive, Notebook, digest, encode

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://github.com/bl4ckb4ll/blackball/blob/e935816130de436c721ab242abe8facbde2e8180/education/shorris-poverty-tutoring-and-material-outcomes.md"
QUOTE = "Shorris had worked as an advertising executive/consultant"
PRIVATE = "Private reminder: ask the reader about their research plans."
ARTICLE = (ROOT / "blackball/article.md").read_bytes()


def example(folder):
    run = folder / "run"
    subprocess.run([ROOT / "truthy/truthy-new", run, "How is the occupation sourced?"], check=True)
    archive = Archive(run)
    title = "blackball:shorris-poverty-tutoring"
    original = archive.publish(title, SOURCE, "Blackball", "Published Markdown", ARTICLE)
    target = archive.select(original, ARTICLE.index(QUOTE.encode()), QUOTE)
    notebook = Notebook(archive, folder / "private")
    note = notebook.note("fixture-agent", target, PRIVATE)
    assert notebook.inspect(note)["text"] == PRIVATE

    revised = ARTICLE.replace(QUOTE.encode(), b"A 1994 review describes Shorris as a former advertising executive and consultant. He")
    revised = revised.replace(b"He and also wrote", b"He also wrote")
    edit = archive.publish(title, "fixture:edit", "fixture-editor", "Attribute occupation inline",
                           revised, original)
    replacement = archive.publish(title, "fixture:replacement", "fixture-editor",
                                  "Replace narrative with research question",
                                  b"What happened to participants' wages?\n", edit)

    # First filing happens only after both editorial changes.
    with (run / "claims.tsv").open("a", encoding="utf8") as stream:
        stream.write(f"occupation\topen\t{QUOTE}\t{original}\tAttribution disputed\n")
    claim = archive.claim("occupation")
    line = next(line for line in ARTICLE.splitlines() if b"Earlier occupational background" in line)
    evidence = archive.evidence(SOURCE + " (excerpt, Earlier occupational background)", line)
    route = "/dispute/human"
    dispute = archive.submit(route, "human", "fixture-reader", target,
                             "The article gives no source for his occupation.", [evidence], claim)
    correction = archive.submit(route, "human", "fixture-reader", target,
                                "I missed the 1994 review cited below. I dispute presenting its "
                                "description without attribution in the opening paragraph.",
                                [evidence], claim, dispute)
    observation = notebook.file_observation(note, "/comment/agent",
                                             "The later bullet explicitly calls the source secondary.")
    return archive, dict(original=original, edit=edit, replacement=replacement, dispute=dispute,
                         correction=correction, observation=observation)


def replay(archive, receipt):
    history = archive.history("/dispute/human", receipt["correction"])
    target = history[0]["target"]
    assert target["revision"] == receipt["original"]
    assert digest(encode(history[0])) == receipt["dispute"]
    assert archive.revision(receipt["replacement"])["previous"] == receipt["edit"]
    assert archive.revision(receipt["edit"])["previous"] == receipt["original"]
    assert archive.body(receipt["original"]) == ARTICLE
    assert QUOTE.encode() not in archive.body(receipt["replacement"])
    agent = archive.history("/comment/agent", receipt["observation"])[0]
    assert agent["target"] == target
    print("Read at bytes [%d,%d)" % (target["start"], target["end"]), target["quote"])
    print("Replacement before filing:", archive.body(receipt["replacement"]).decode().strip())
    for row in history + [agent]:
        print(row["route"], row["author"], row["text"])


if __name__ == "__main__":
    import sys
    folder = Path(sys.argv[1])
    archive, receipt = example(folder)
    (folder / "receipt.json").write_bytes(encode(receipt))
    (folder / "index.jsonl").write_bytes(b"".join(map(encode, archive.index())))
    replay(archive, receipt)
