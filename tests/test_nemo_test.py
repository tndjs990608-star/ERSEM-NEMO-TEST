"""Offline unit tests. These do NOT compile or run NEMO."""
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import nemo_test


class TestCouplingHarness(unittest.TestCase):
    def test_short_namelist_changes_exact_keys(self):
        input_text = """
&namrun
 nn_it000 = 1
 nn_itend = 87600 ! original
 nn_stock = 87600
 nn_write = 240
/
"""
        updated = nemo_test.shorten_namelist(input_text, 24)
        self.assertIn("nn_it000 = 1", updated)
        self.assertIn("nn_itend = 24", updated)
        self.assertIn("nn_stock = 24", updated)
        self.assertIn("nn_write = 24", updated)
        self.assertNotIn("87600", updated)

    def test_short_namelist_rejects_missing_key(self):
        with self.assertRaises(nemo_test.TestError):
            nemo_test.shorten_namelist("nn_itend = 9\n", 10)

    def test_fails_if_required_file_missing(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(nemo_test.TestError):
                nemo_test.require(Path(temporary) / "missing", "test missing")

    def test_tar_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "unsafe.tar"
            with tarfile.open(archive, "w") as tf:
                blob = b"test"
                item = tarfile.TarInfo("../outside.txt")
                item.size = len(blob)
                tf.addfile(item, io.BytesIO(blob))
            with self.assertRaises(nemo_test.TestError):
                nemo_test.extract_safe(archive, root / "target")
            self.assertFalse((root / "outside.txt").exists())

    def test_tar_allows_regular_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "safe.tar"
            with tarfile.open(archive, "w") as tf:
                blob = b"example"
                item = tarfile.TarInfo("INPUTS/test.nc")
                item.size = len(blob)
                tf.addfile(item, io.BytesIO(blob))
            output = root / "output"
            output.mkdir()
            nemo_test.extract_safe(archive, output)
            self.assertEqual((output / "INPUTS/test.nc").read_bytes(), b"example")

    @patch("nemo_test.subprocess.check_output")
    def test_generated_arch_has_fabm_xios_and_netcdf(self, check_output):
        check_output.side_effect = ["/usr/include\n", "-L/usr/lib -lnetcdff -lnetcdf\n"]
        result = nemo_test.config_arch(Path("/opt/xios"), Path("/opt/fabm"))
        self.assertIn("-L/usr/lib -lnetcdff", result)
        self.assertIn("%FABM_LIB", result)
        self.assertIn("mpif90", result)
        self.assertIn("/opt/xios", result)

    @patch("nemo_test.tool", return_value="/usr/bin/ncdump")
    @patch("nemo_test.subprocess.run")
    def test_old_netcdf_is_excluded(self, run, _tool):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "old.nc"
            output.write_bytes(b"old")
            found, files = nemo_test.inspect_outputs(root, after=output.stat().st_mtime + 5)
            self.assertEqual(found, [])
            self.assertEqual(files, [])
            run.assert_not_called()

    @patch("nemo_test.tool", return_value="/usr/bin/ncdump")
    @patch("nemo_test.subprocess.run")
    def test_detects_only_real_output_vars(self, run, _tool):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "model-output.nc").write_bytes(b"fake")
            (root / "input.nc").write_bytes(b"fake")
            (root / "linked.nc").symlink_to(root / "input.nc")
            run.return_value.returncode = 0
            run.return_value.stdout = "float N3_n(time_counter, depth); double O2_o(time_counter, depth);"
            found, files = nemo_test.inspect_outputs(root)
            self.assertEqual(found, ["N3_n", "O2_o"])
            self.assertEqual(len(files), 2)
            self.assertNotIn("linked.nc", files)


if __name__ == "__main__":
    unittest.main()
