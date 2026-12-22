"""Policy validations for Databricks Asset Bundles.

Project: designer-workflows
Environments: DEV and TEST
Databricks job: wf01_bookings
"""

import json
import re
import sys
from pathlib import Path


# -----------------------------------------
# PROJECT CONFIGURATION
# -----------------------------------------

ALLOWED_TARGETS = {
    "personal",
    "dev",
    "test",
}

EXPECTED_CATALOGS = {
    "personal": "designer_dev",
    "dev": "designer_dev",
    "test": "designer_test",
}

REQUIRED_TAGS = {
    "cmdb_app_id",
    "owner",
    "env",
    "data_classification",
}

ALLOWED_CLASSIFICATIONS = {
    "public",
    "internal",
    "confidential",
    "restricted",
}

EXPECTED_SCHEMA = "wf01_bookings"


# -----------------------------------------
# POLICY VALIDATION
# -----------------------------------------

def check(bundle):
    """Validate a resolved Databricks Asset Bundle."""

    errors = []

    if not isinstance(bundle, dict):
        return ["Bundle must be a JSON object"]

    bundle_config = bundle.get("bundle", {})

    if not isinstance(bundle_config, dict):
        return ["Invalid bundle configuration"]

    target = bundle_config.get("target", "")

    # -----------------------------------------
    # TARGET VALIDATION
    # -----------------------------------------

    if target not in ALLOWED_TARGETS:
        errors.append(
            f"Invalid deployment target: {target}"
        )
        return errors

    expected_env = (
        "dev" if target == "personal" else target
    )

    expected_catalog = EXPECTED_CATALOGS[target]

    resources = bundle.get("resources", {})

    if not isinstance(resources, dict):
        return ["Invalid resources configuration"]

    jobs = resources.get("jobs", {})

    if not isinstance(jobs, dict) or not jobs:
        errors.append(
            "No Databricks jobs found in bundle"
        )
        return errors

    # -----------------------------------------
    # VALIDATE EACH JOB
    # -----------------------------------------

    for job_key, job in jobs.items():

        if not isinstance(job, dict):
            errors.append(
                f"{job_key}: Invalid job configuration"
            )
            continue

        # -----------------------------------------
        # R1: JOB NAMING CONVENTION
        # -----------------------------------------

        job_name = job.get("name", "")

        pattern = (
            rf"(?:\[dev [^\]\r\n]+\] )?"
            rf"{re.escape(expected_env)}-wf\d{{2}}-[a-z0-9-]+"
        )

        if not isinstance(job_name, str) or not re.fullmatch(
            pattern, job_name
        ):
            errors.append(
                f"R1 {job_key}: Invalid job name "
                f"'{job_name}'"
            )

        # -----------------------------------------
        # R2: REQUIRED JOB TAGS
        # -----------------------------------------

        tags = job.get("tags", {})

        if not isinstance(tags, dict):
            errors.append(
                f"R2 {job_key}: Tags must be a mapping"
            )
            tags = {}

        missing_tags = REQUIRED_TAGS - set(tags)

        if missing_tags:
            errors.append(
                f"R2 {job_key}: Missing required tags "
                f"{sorted(missing_tags)}"
            )

        for tag_name in REQUIRED_TAGS & set(tags):
            value = tags[tag_name]

            if not isinstance(value, str) or not value.strip():
                errors.append(
                    f"R2 {job_key}: Tag '{tag_name}' "
                    "must not be empty"
                )

        # -----------------------------------------
        # VALIDATE JOB PARAMETERS
        # -----------------------------------------

        parameters = job.get("parameters", [])

        if not isinstance(parameters, list):
            errors.append(
                f"{job_key}: Parameters must be a list"
            )
            parameters = []

        parameter_map = {}

        for parameter in parameters:

            if not isinstance(parameter, dict):
                errors.append(
                    f"{job_key}: Invalid parameter entry"
                )
                continue

            name = parameter.get("name")

            if not isinstance(name, str) or not name:
                errors.append(
                    f"{job_key}: Parameter name is missing"
                )
                continue

            parameter_map.setdefault(name, []).append(
                parameter.get("default")
            )

        # -----------------------------------------
        # R3: CATALOG VALIDATION
        # -----------------------------------------

        catalogs = parameter_map.get("catalog", [])

        if not catalogs:
            errors.append(
                f"R3 {job_key}: Catalog parameter missing"
            )

        for catalog in catalogs:
            if catalog != expected_catalog:
                errors.append(
                    f"R3 {job_key}: Catalog must be "
                    f"'{expected_catalog}', got '{catalog}'"
                )

        # -----------------------------------------
        # R4: ENVIRONMENT TAG VALIDATION
        # -----------------------------------------

        if tags.get("env") != expected_env:
            errors.append(
                f"R4 {job_key}: Environment tag must be "
                f"'{expected_env}'"
            )

        # -----------------------------------------
        # R5: TEST PERMISSION RESTRICTIONS
        # -----------------------------------------

        if target == "test":

            permissions = job.get("permissions", [])

            if not isinstance(permissions, list):
                errors.append(
                    f"R5 {job_key}: Invalid permissions"
                )
                permissions = []

            for permission in permissions:

                if not isinstance(permission, dict):
                    errors.append(
                        f"R5 {job_key}: Invalid permission entry"
                    )
                    continue

                if "user_name" in permission:
                    errors.append(
                        f"R5 {job_key}: Individual user "
                        "permissions are not allowed in TEST"
                    )

        # -----------------------------------------
        # R6: DUPLICATE CATALOG PARAMETERS
        # -----------------------------------------

        if len(catalogs) > 1:
            errors.append(
                f"R6 {job_key}: Duplicate catalog parameters"
            )

        # -----------------------------------------
        # R7: SCHEMA VALIDATION
        # -----------------------------------------

        schemas = parameter_map.get("schema", [])

        if not schemas:
            errors.append(
                f"R7 {job_key}: Schema parameter missing"
            )

        elif len(schemas) > 1:
            errors.append(
                f"R7 {job_key}: Duplicate schema parameters"
            )

        elif schemas[0] != EXPECTED_SCHEMA:
            errors.append(
                f"R7 {job_key}: Schema must be "
                f"'{EXPECTED_SCHEMA}'"
            )

        # -----------------------------------------
        # R8: JOB TASK VALIDATION
        # -----------------------------------------

        tasks = job.get("tasks", [])

        if not isinstance(tasks, list) or not tasks:
            errors.append(
                f"R8 {job_key}: At least one task is required"
            )
            tasks = []

        task_keys = []

        for task in tasks:

            if not isinstance(task, dict):
                errors.append(
                    f"R8 {job_key}: Invalid task configuration"
                )
                continue

            task_key = task.get("task_key")

            if not isinstance(task_key, str) or not task_key:
                errors.append(
                    f"R8 {job_key}: Task key is missing"
                )
            else:
                task_keys.append(task_key)

            # Existing Lakeflow Designer job uses a notebook task.
            if job_key == "wf01_bookings":

                notebook_task = task.get("notebook_task")

                if not isinstance(notebook_task, dict):
                    errors.append(
                        f"R8 {job_key}: Notebook task required"
                    )
                    continue

                notebook_path = notebook_task.get(
                    "notebook_path", ""
                )

                if (
                    not isinstance(notebook_path, str)
                    or not notebook_path.strip()
                ):
                    errors.append(
                        f"R8 {job_key}: Notebook path missing"
                    )

        # -----------------------------------------
        # R9: DUPLICATE TASK KEYS
        # -----------------------------------------

        if len(task_keys) != len(set(task_keys)):
            errors.append(
                f"R9 {job_key}: Duplicate task keys found"
            )

        # -----------------------------------------
        # R10: DATA CLASSIFICATION
        # -----------------------------------------

        classification = tags.get(
            "data_classification"
        )

        if classification not in ALLOWED_CLASSIFICATIONS:
            errors.append(
                f"R10 {job_key}: Invalid data classification "
                f"'{classification}'"
            )

    return errors


# -----------------------------------------
# COMMAND-LINE EXECUTION
# -----------------------------------------

def main():
    """Run policy validation against bundle JSON files."""

    if len(sys.argv) < 2:
        print(
            "ERROR: Provide at least one bundle JSON file"
        )
        return 1

    failed = False

    for filename in sys.argv[1:]:

        path = Path(filename)

        if not path.is_file():
            print(
                f"::error::File not found: {filename}"
            )
            failed = True
            continue

        try:

            with path.open(encoding="utf-8") as file:
                bundle = json.load(file)

            errors = check(bundle)

            if errors:

                failed = True

                for error in errors:
                    print(
                        f"::error file={filename}::{error}"
                    )

            else:
                print(
                    f"PASS: Policy validation successful "
                    f"for {filename}"
                )

        except (OSError, json.JSONDecodeError) as error:

            print(
                f"::error file={filename}::{error}"
            )
            failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
