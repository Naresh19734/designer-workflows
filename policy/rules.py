"""Policy validations for Databricks Asset Bundles."""

import json
import re
import sys
from pathlib import Path


# Required job tags
REQUIRED_TAGS = {
    "cmdb_app_id",
    "owner",
    "env",
    "data_classification",
}

# Allowed Databricks deployment targets
ALLOWED_TARGETS = {"personal", "dev", "test"}

# Allowed catalog for each deployment target
EXPECTED_CATALOGS = {
    "personal": "designer_dev",
    "dev": "designer_dev",
    "test": "designer_test",
}


def check(bundle):
    """Validate Databricks bundle configuration."""

    errors = []

    # Get deployment target
    target = bundle.get("bundle", {}).get("target", "")

    if target not in ALLOWED_TARGETS:
        errors.append(f"Invalid target: {target}")
        return errors

    # Personal target uses DEV environment
    expected_env = "dev" if target == "personal" else target

    # Get expected catalog for target
    expected_catalog = EXPECTED_CATALOGS[target]

    # Get Databricks jobs
    jobs = bundle.get("resources", {}).get("jobs", {})

    if not jobs:
        errors.append("No jobs found in bundle")
        return errors

    for job_key, job in jobs.items():

        # ----------------------------------------
        # Rule 1: Validate job name
        # ----------------------------------------

        job_name = job.get("name", "")

        # Allow optional Databricks development prefix
        # Example:
        # [dev naresh_karhale] dev-wf01-bookings
        # dev-wf01-bookings

        pattern = (
            rf"(?:\[dev [^\]\r\n]+\] )?"
            rf"{re.escape(expected_env)}-wf\d{{2}}-[a-z0-9-]+"
        )

        if not re.fullmatch(pattern, job_name):
            errors.append(
                f"R1 {job_key}: Invalid job name '{job_name}'"
            )

        # ----------------------------------------
        # Rule 2: Validate required tags
        # ----------------------------------------

        tags = job.get("tags", {})

        missing_tags = REQUIRED_TAGS - set(tags)

        if missing_tags:
            errors.append(
                f"R2 {job_key}: Missing tags {sorted(missing_tags)}"
            )

        # ----------------------------------------
        # Rule 3: Validate catalog parameter
        # ----------------------------------------

        parameters = job.get("parameters", [])

        catalog_found = False

        for parameter in parameters:

            if parameter.get("name") == "catalog":

                catalog_found = True
                actual_catalog = parameter.get("default")

                if actual_catalog != expected_catalog:
                    errors.append(
                        f"R3 {job_key}: Catalog must be "
                        f"'{expected_catalog}' for target "
                        f"'{target}', found '{actual_catalog}'"
                    )

        if not catalog_found:
            errors.append(
                f"R3 {job_key}: Catalog parameter missing"
            )

        # ----------------------------------------
        # Rule 4: Validate environment tag
        # ----------------------------------------

        if tags.get("env") != expected_env:
            errors.append(
                f"R4 {job_key}: Environment tag must be "
                f"'{expected_env}'"
            )

        # ----------------------------------------
        # Rule 5: Restrict user permissions in TEST
        # ----------------------------------------

        if target == "test":

            for permission in job.get("permissions", []):

                if "user_name" in permission:
                    errors.append(
                        f"R5 {job_key}: Individual user "
                        "permissions are not allowed in TEST"
                    )

    return errors


def main():
    """Execute policy validation."""

    if len(sys.argv) < 2:
        print("ERROR: Provide at least one bundle JSON file")
        return 1

    failed = False

    for filename in sys.argv[1:]:

        path = Path(filename)

        if not path.is_file():
            print(f"::error::File not found: {filename}")
            failed = True
            continue

        try:

            with path.open(encoding="utf-8") as file:
                bundle = json.load(file)

            errors = check(bundle)

            if errors:

                failed = True

                for error in errors:
                    print(f"::error file={filename}::{error}")

            else:
                print(f"PASS: {filename}")

        except (OSError, json.JSONDecodeError) as error:

            print(f"::error file={filename}::{error}")
            failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
