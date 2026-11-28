"""Build the offline study workspace from the same modules as the Streamlit app."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent


def build(output, esbuild):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for path in ROOT.glob("*.mjs"):
            (root / path.name).write_bytes(path.read_bytes())
        main = (
            (root / "workspace.mjs")
            .read_text()
            .replace(
                "new URL('./analysis-worker.mjs', import.meta.url)",
                "window.alIlmWorker",
            )
        )
        main = main.replace(
            "for (const name of Object.keys(pages))",
            "for (const name of ['Work','Past papers','Notebook','Active recall','Source research','Data analysis','Artifacts','Tasks','Settings'])",
        )
        start = main.rindex("show('Chat');")
        main = main[:start] + main[start:].replace("show('Chat');", "show('Work');", 1)
        (root / "workspace.mjs").write_text(main)
        bundle = subprocess.check_output(
            [
                esbuild,
                str(root / "workspace.mjs"),
                "--bundle",
                "--format=iife",
                "--external:./device-runtime/*",
                "--target=safari16",
                "--minify",
            ],
            text=True,
        )
    init = """window.alIlmPortable=true;
window.alIlmCloud={fetch:async()=>new Response(JSON.stringify({error:'This operation requires the Streamlit or personal-host edition.'}),{status:400,headers:{'Content-Type':'application/json'}})};
window.alIlmWorker=URL.createObjectURL(new Blob([WORKER],{type:'text/javascript'}));
""".replace("WORKER", json.dumps((ROOT / "analysis-worker.mjs").read_text()))
    html = (
        (ROOT / "index.html")
        .read_text()
        .replace(
            '<link rel="stylesheet" href="./style.css" />',
            "<style>" + (ROOT / "style.css").read_text() + "</style>",
        )
        .replace("Private workspace", "Portable study workspace")
        .replace(
            '<script type="module" src="./workspace.mjs"></script>',
            "<script>"
            + (init + bundle).replace("</script", "<\\/script")
            + "</script>",
        )
    )
    output.write_text(html)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--esbuild", default="esbuild")
    args = parser.parse_args()
    build(args.output, args.esbuild)
