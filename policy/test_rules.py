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
        return self.bundle["resources"]["jobs"]["wf01_bookings"]

    def test_01_valid_dev_bundle(self):
        self.assertEqual(check(self.bundle), [])

    def test_02_invalid_target(self):
        self.bundle["bundle"]["target"] = "prod"
        self.assertTrue(check(self.bundle))

    def test_03_missing_jobs(self):
        self.bundle["resources"]["jobs"] = {}
        self.assertTrue(check(self.bundle))

    def test_04_invalid_job_name(self):
        self.get_job()["name"] = "invalid-job"
        self.assertTrue(check(self.bundle))

    def test_05_missing_required_tag(self):
        del self.get_job()["tags"]["owner"]
        self.assertTrue(check(self.bundle))

    def test_06_invalid_catalog(self):
        self.get_job()["parameters"][0]["default"] = "workspace"
        self.assertTrue(check(self.bundle))

    def test_07_invalid_environment_tag(self):
        self.get_job()["tags"]["env"] = "test"
        self.assertTrue(check(self.bundle))

    def test_08_individual_user_permission_in_test(self):
        self.bundle["bundle"]["target"] = "test"
        self.get_job()["name"] = "test-wf01-bookings"
        self.get_job()["tags"]["env"] = "test"
        self.get_job()["parameters"][0]["default"] = "designer_test"

        self.get_job()["permissions"] = [
            {
                "user_name": "example@example.com",
                "level": "CAN_MANAGE"
            }
        ]

        self.assertTrue(check(self.bundle))

    def test_09_missing_schema(self):
        self.get_job()["parameters"] = [
            {
                "name": "catalog",
                "default": "designer_dev"
            }
        ]
        self.assertTrue(check(self.bundle))

    def test_10_duplicate_task_keys(self):
        task = copy.deepcopy(self.get_job()["tasks"][0])
        self.get_job()["tasks"].append(task)
        self.assertTrue(check(self.bundle))

    def test_11_missing_notebook_path(self):
        self.get_job()["tasks"][0]["notebook_task"]["notebook_path"] = ""
        self.assertTrue(check(self.bundle))

    def test_12_invalid_data_classification(self):
        self.get_job()["tags"]["data_classification"] = "unknown"
        self.assertTrue(check(self.bundle))

    def test_13_valid_test_bundle(self):
        self.bundle["bundle"]["target"] = "test"
        self.get_job()["name"] = "test-wf01-bookings"
        self.get_job()["tags"]["env"] = "test"
        self.get_job()["parameters"][0]["default"] = "designer_test"

        self.assertEqual(check(self.bundle), [])


if __name__ == "__main__":
    unittest.main()
