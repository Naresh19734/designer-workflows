"""Unit tests for Databricks Asset Bundle policy rules."""

import copy
import unittest

from rules import check


class TestDatabricksPolicies(unittest.TestCase):

    def setUp(self):
        """Create a valid DEV bundle for each test."""

        self.bundle = {
            "bundle": {
                "target": "dev"
            },
            "resources": {
                "jobs": {
                    "wf01_bookings": {
                        "name": "dev-wf01-bookings",
                        "tags": {
                            "cmdb_app_id": "REQ-L1-013",
                            "owner": "designer-pilot",
                            "env": "dev",
                            "data_classification": "internal"
                        },
                        "parameters": [
                            {
                                "name": "catalog",
                                "default": "designer_dev"
                            },
                            {
                                "name": "schema",
                                "default": "wf01_bookings"
                            }
                        ],
                        "tasks": [
                            {
                                "task_key": "run_visual_data_prep",
                                "notebook_task": {
                                    "notebook_path": (
                                        "../src/wf01_bookings/"
                                        "wf01_bookings.designer.ipynb"
                                    )
                                }
                            }
                        ],
                        "permissions": []
                    }
                }
            }
        }

    def get_job(self):
        """Return the wf01_bookings job configuration."""
        return self.bundle["resources"]["jobs"]["wf01_bookings"]

    def make_test_bundle(self):
        """Convert the valid DEV bundle into a valid TEST bundle."""

        self.bundle["bundle"]["target"] = "test"

        job = self.get_job()

        job["name"] = "test-wf01-bookings"
        job["tags"]["env"] = "test"
        job["parameters"][0]["default"] = "designer_test"

    def assert_rule_error(self, rule):
        """Verify that a specific policy rule rejects the bundle."""

        errors = check(self.bundle)

        self.assertTrue(
            any(error.startswith(rule + " ") for error in errors),
            f"Expected {rule} error, got: {errors}"
        )

    # ----------------------------------------
    # Valid bundle tests
    # ----------------------------------------

    def test_01_valid_dev_bundle(self):
        """Valid DEV bundle should pass."""
        self.assertEqual(check(self.bundle), [])

    def test_02_valid_test_bundle(self):
        """Valid TEST bundle should pass."""

        self.make_test_bundle()

        self.assertEqual(check(self.bundle), [])

    def test_03_valid_personal_bundle(self):
        """Personal target should follow DEV rules."""

        self.bundle["bundle"]["target"] = "personal"

        self.assertEqual(check(self.bundle), [])

    # ----------------------------------------
    # Target validation
    # ----------------------------------------

    def test_04_invalid_target(self):
        """Production target should be rejected."""

        self.bundle["bundle"]["target"] = "prod"

        errors = check(self.bundle)

        self.assertTrue(
            any("Invalid target" in error for error in errors)
        )

    def test_05_missing_jobs(self):
        """Bundle without jobs should be rejected."""

        self.bundle["resources"]["jobs"] = {}

        errors = check(self.bundle)

        self.assertIn("No jobs found in bundle", errors)

    # ----------------------------------------
    # R1: Job naming validation
    # ----------------------------------------

    def test_06_invalid_job_name(self):
        """Invalid job naming should fail R1."""

        self.get_job()["name"] = "invalid-job"

        self.assert_rule_error("R1")

    def test_07_valid_dev_job_prefix(self):
        """Databricks development prefix should be accepted."""

        self.get_job()["name"] = (
            "[dev naresh_karhale] dev-wf01-bookings"
        )

        self.assertEqual(check(self.bundle), [])

    # ----------------------------------------
    # R2: Required tags
    # ----------------------------------------

    def test_08_missing_required_tag(self):
        """Missing owner tag should fail R2."""

        del self.get_job()["tags"]["owner"]

        self.assert_rule_error("R2")

    def test_09_missing_multiple_tags(self):
        """Multiple missing required tags should fail R2."""

        del self.get_job()["tags"]["owner"]
        del self.get_job()["tags"]["cmdb_app_id"]

        self.assert_rule_error("R2")

    # ----------------------------------------
    # R3: Catalog validation
    # ----------------------------------------

    def test_10_invalid_dev_catalog(self):
        """Incorrect DEV catalog should fail R3."""

        self.get_job()["parameters"][0]["default"] = "workspace"

        self.assert_rule_error("R3")

    def test_11_invalid_test_catalog(self):
        """Incorrect TEST catalog should fail R3."""

        self.make_test_bundle()

        self.get_job()["parameters"][0]["default"] = "designer_dev"

        self.assert_rule_error("R3")

    def test_12_missing_catalog_parameter(self):
        """Missing catalog parameter should fail R3."""

        self.get_job()["parameters"] = [
            {
                "name": "schema",
                "default": "wf01_bookings"
            }
        ]

        self.assert_rule_error("R3")

    # ----------------------------------------
    # R4: Environment tag validation
    # ----------------------------------------

    def test_13_invalid_dev_environment_tag(self):
        """Incorrect DEV environment tag should fail R4."""

        self.get_job()["tags"]["env"] = "test"

        self.assert_rule_error("R4")

    def test_14_invalid_test_environment_tag(self):
        """Incorrect TEST environment tag should fail R4."""

        self.make_test_bundle()

        self.get_job()["tags"]["env"] = "dev"

        self.assert_rule_error("R4")

    # ----------------------------------------
    # R5: TEST permission restrictions
    # ----------------------------------------

    def test_15_individual_user_permission_in_test(self):
        """Individual user permissions must fail R5 in TEST."""

        self.make_test_bundle()

        self.get_job()["permissions"] = [
            {
                "user_name": "example@example.com",
                "level": "CAN_MANAGE"
            }
        ]

        self.assert_rule_error("R5")

    def test_16_group_permission_allowed_in_test(self):
        """Group permissions should be allowed in TEST."""

        self.make_test_bundle()

        self.get_job()["permissions"] = [
            {
                "group_name": "data-engineers",
                "level": "CAN_MANAGE"
            }
        ]

        self.assertEqual(check(self.bundle), [])

    def test_17_user_permission_allowed_in_dev(self):
        """Current policy allows individual users in DEV."""

        self.get_job()["permissions"] = [
            {
                "user_name": "example@example.com",
                "level": "CAN_MANAGE"
            }
        ]

        self.assertEqual(check(self.bundle), [])


if __name__ == "__main__":
    unittest.main()
