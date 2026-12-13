"""Build an isolated Sites checkout from deterministic synthetic fixtures only."""
import json
import secrets
import shutil
from pathlib import Path

from app import db, fixtures, repository
from app.catalog import ZONES
from app.domain import REASONS
from app.main import CSP, metadata
from app.policy import REFERENCE, RECEIPT, SUBJECT, PROVIDER, canonical

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / ".local/site"


def export_seed():
    # Never open the user's operational database. Only deterministic fictional cases are exported.
    engine = db.make_engine("sqlite:///:memory:")
    with db.write(engine) as conn:
        db.meta.create_all(conn)
        fixtures.seed(conn, secrets.token_bytes(32))
        summary = repository.summary(conn)
    engine.dispose()
    columns = ["ref", "zone", "sector", "org", "loss", "amount", "channel", "evidence",
               "priority", "created_at", "updated_at", "status", "version", "evidence_score"]
    records = []
    for case, _, _ in fixtures.generate():
        receipt = case["receipt"]
        followups = [[f[k] for k in ["day","operating","jobs","revenue","needs","at"]]
                     for f in case["followups"]]
        records.append([*[case[k] for k in columns], list(case["indicators"].values()),
                        [receipt["code"], receipt["month"], receipt["digest"]] if receipt else None,
                        followups])
    return {"catalog": metadata(), "groups": summary["groups"], "columns": columns,
            "rows": records, "reasons": REASONS, "csp": CSP,
            "patterns":{"ref": REFERENCE,"proof":RECEIPT,"profile":SUBJECT,"provider":PROVIDER}}


def main():
    manifest = TARGET / ".openai/hosting.json"
    if not manifest.exists():
        raise SystemExit("Initialize the Sites checkout first. See docs/DEPLOYMENT.md.")
    config=json.loads(manifest.read_text())
    config.update(d1="DB", r2=None)
    manifest.write_text(json.dumps(config, indent=2)+"\n")
    for name in ["build.mjs","worker.mjs","schema.ts","drizzle.config.ts"]:
        shutil.copy2(ROOT/"hosting"/name, TARGET/name)
    for name, src in [("web",ROOT/"web"),("drizzle",ROOT/"hosting/drizzle")]:
        shutil.copytree(src, TARGET/name, dirs_exist_ok=True)
    (TARGET/"seed.json").write_text(canonical(export_seed()))
    (TARGET/".gitignore").write_text("dist/\nnode_modules/\n.wrangler/\n.sites-runtime/\n")
    print(f"Prepared {len(ZONES)} simulated survey zones in the isolated deployment checkout.")


if __name__=="__main__":
    main()
