"""Lab policy rules over `databricks bundle validate --output json`."""
import json
import re
import sys

REQUIRED_TAGS = {"cmdb_app_id", "owner", "env", "data_classification"}
GUARDED = {"test", "preprod", "prod"}


def check(b):
    target = b["bundle"]["target"]
    errs = []
    for key, job in b.get("resources", {}).get("jobs", {}).items():
        if not re.fullmatch(rf"{target}-wf\d{{2}}-[a-z0-9-]+", job.get("name", "")):
            errs.append(f"R1 {key}: job name must be '{target}-wfNN-<name>'")
        missing = REQUIRED_TAGS - set(job.get("tags", {}))
        if missing:
            errs.append(f"R2 {key}: missing tags {sorted(missing)}")
        for p in job.get("parameters", []):
            if p.get("name") == "catalog" and p.get("default") != f"designer_{target}":
                errs.append(f"R3 {key}: catalog must be designer_{target}")
        if target in GUARDED:
            for perm in job.get("permissions", []):
                if "user_name" in perm:
                    errs.append(f"R6 {key}: no individual users in job permissions above DEV")
    if target in GUARDED and not b.get("run_as", {}).get("service_principal_name"):
        errs.append(f"R5 bundle: run_as must be a service principal in {target}")
    return errs


if __name__ == "__main__":
    failed = False
    for path in sys.argv[1:]:
        with open(path) as fh:
            for e in check(json.load(fh)):
                print(f"::error file={path}::{e}")
                failed = True
    sys.exit(1 if failed else 0)
