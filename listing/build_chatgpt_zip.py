"""Check the ChatGPT plugin package and build listing/pocketman-chatgpt.zip."""

import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent / "chatgpt"
OUT = Path(__file__).parent / "pocketman-chatgpt.zip"


def main() -> None:
    plugin = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    json.loads((ROOT / "mcp.json").read_text(encoding="utf-8"))
    openai = plugin["extensions"]["com.openai"]
    ui, cases = openai["interface"], openai["review"]["test_cases"]

    assert len(ui["displayName"]) <= 30 and len(ui["shortDescription"]) <= 30
    assert len(ui["longDescription"]) <= 4000 and len(plugin["keywords"]) <= 25
    assert len(ui["defaultPrompt"]) <= 3 and all(len(p) <= 128 for p in ui["defaultPrompt"])
    assert len(cases["positive"]) == 5 and len(cases["negative"]) == 3
    assert all(isinstance(c["tools_triggered"], str) for c in cases["positive"])
    assert "REPLACE_WITH" not in json.dumps(plugin)
    for ref in (ui["logo"], ui["logoDark"], ui["composerIcon"], ui["composerIconDark"], openai["onboardingSkill"]):
        assert (ROOT / ref).is_file(), ref

    files = [p for p in sorted(ROOT.rglob("*")) if p.is_file() and not p.name.startswith(".")]
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(ROOT).as_posix())
    print(f"{OUT} ({len(files)} files)")


if __name__ == "__main__":
    main()
