# Disputing the version you read

Run from this extracted directory on POSIX with Python 3.10+ and sh. No network or installation needed.

    python3 -m unittest -v
    python3 -m blackball.example fresh
    python3 -m truthy.reader fresh/run index
    echo '{"route":"/dispute/human","key":"895664fb5fd5d25eb3ca4f7f518e788de8b5e47112b01874c1f7ca679b7da505"}' | python3 -m truthy.reader fresh/run history

Use an unused directory instead of fresh on repeat runs. demo/run already contains the shareable example. The demo notebook is omitted. Running the example creates a local one with fictional text. Keep it outside shared and backed-up publication directories.

## What the reader saw

[Blackball's article](https://github.com/bl4ckb4ll/blackball/blob/e935816130de436c721ab242abe8facbde2e8180/education/shorris-poverty-tutoring-and-material-outcomes.md) says “Shorris had worked as an advertising executive/consultant” at UTF-8 bytes [869,926). The full Markdown is included as blackball/article.md, Git blob d451e94b856f69ba23d68d1ca7c9a1266dda2482. A later bullet attributes the description to a 1994 review. The frozen excerpt documents what Blackball said about its sourcing. It cannot independently verify Shorris's occupation.

In the simulation an editor adds the attribution inline and then replaces the entire article with a question about wages. Only then does a reader file against the original, saying there was no source. The reader subsequently acknowledges the citation and disputes the placement of the attribution. Both statements survive. The reader, agent, edits and submissions are fictional. The original is real.

## File protocol v1

[Truthy initializer](https://github.com/bl4ckb4ll/truthy/blob/ad7ec3095643cf1d85fec5f3f228b45c131bbf2c/bin/truthy-new) is included unchanged. Use an existing run or initialize one with truthy/truthy-new RUN QUESTION. The shared library in truthy/annotations.py writes under RUN/annotations-v1. Blackball's adapter in blackball/example.py captures a publication and uses that same library. No database, server or live Git lookup.

* sha256/ holds raw bytes. revisions/ holds publication manifests. Each filename is the lowercase SHA-256 of the exact file. Record bytes are Python JSON with sorted keys, compact separators, UTF-8, no ASCII escaping and a final LF. No text normalization. The manifest binds a stable publication name, source, attributed author, change description, body digest and optional previous manifest. Keep all ancestors. Multiple successors may coexist.
* Capture the exact representation served and retain its manifest ID with the reader's copy. A rendered page needs its own frozen representation if it differs from Markdown. Select by manifest, zero-based byte start and exact quote. End is exclusive. Never search for a similar passage on a newer page. A different target needs a separate submission.
* Each route below maps directly under annotations-v1. Each file binds its route, author, wording, target, evidence list, optional claim and optional predecessor. Identical submissions deduplicate. Corrections must keep the same route, author, target and claim. Branches remain visible. No vote tally, status mutation or inference about historical causation follows.

| Human | Agent |
|---|---|
| /dispute/human | /dispute/agent |
| /flag/human | /flag/agent |
| /comment/human | /comment/agent |
| /agree/human | /agree/agent |

* An optional claim link freezes the complete five-column claims.tsv plus a unique claim ID. Only use a shareable table. A regenerated index joins that pair to a revision and passage for each filing. No claim row is required. demo/index.jsonl is a derived view. Preserve receipts separately to detect missing submissions.
* The reader can list notebook filenames and inspect any by key. Explicit filing takes separate public wording and copies only the target and agent identity. The notebook uses owner permissions. Share only the intended public records. Review evidence before adding it because even unreferenced objects stay in the run.

## Local requests

Use python3 -m truthy.reader RUN OPERATION with one JSON object on standard input. Keys below match the Python API. Save returned IDs and use the complete select result as target.

    publish  {"publication":"story","source":"edition-1","author":"editor","change":"first","file":"blackball/article.md"}
    select   {"revision":"MANIFEST","start":869,"quote":"Shorris had worked as an advertising executive/consultant"}
    read     {"revision":"MANIFEST"}
    evidence {"source":"local document","file":"blackball/article.md"}
    /flag/human {"role":"human","author":"reader-1","target":{},"text":"Check attribution."}
    history  {"route":"/flag/human","key":"SUBMISSION"}

Replace {} with the target object. Add previous to publish for a successor. Add evidence as an array of evidence results, claim_id for a current row, or corrects for an earlier submission on the same route. If the table changed, pass the prior claim object verbatim as claim when correcting. index takes no input.

Use --notebook PRIVATE_DIRECTORY for these operations.

    note {"agent":"agent-1","target":{},"text":"Private draft"}
    inspect {"key":"NOTE"}
    file-observation {"key":"NOTE","route":"/comment/agent","public_text":"Reviewed wording"}

This CLI trusts the local operator and directory. Never expose it directly to remote requests. Roles and names are assertions. A service must authenticate principals, derive roles, authorize publication and notebook access, and constrain file reads. Hashes verify retained bytes relative to known IDs. They cannot prove identity, reading, time, completeness or permanence. Keep trusted receipts and independent backups. No automatic migration of disputes, source adjudication or narrative generation is implemented.
