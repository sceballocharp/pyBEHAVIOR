import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import loadmat, savemat

from stim_merge import merge_sound_files


class MergeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.a, self.b, self.out = [Path(folder.name) / name for name in
                                    ("a.mat", "b.mat", "merged.mat")]
        cells = np.empty((1, 1), dtype=object)
        cells[0, 0] = np.array([5, 6, 7])
        savemat(self.a, {"Sound": cells, "Int_sd": [30], "Extra": [1]})
        savemat(self.b, {"Sound": [[1, 3], [2, 4]], "Int_sd": [10, 20]})

    def test_order_and_metadata(self):
        ranges, skipped = merge_sound_files([self.b, self.a], self.out)
        self.assertEqual(ranges, [(1, 2), (3, 3)])
        self.assertEqual(skipped, ["Extra"])
        data = loadmat(self.out, squeeze_me=True)
        self.assertEqual([x.tolist() for x in data["Sound"]], [[1, 2], [3, 4], [5, 6, 7]])
        self.assertEqual(data["Int_sd"].tolist(), [10, 20, 30])

    def test_protect_source(self):
        before = self.a.read_bytes()
        with self.assertRaises(ValueError):
            merge_sound_files([self.a, self.b], self.a)
        self.assertEqual(self.a.read_bytes(), before)

    def test_missing_sound_preserves_destination(self):
        savemat(self.b, {"Other": [0]})
        self.out.write_bytes(b"existing")
        with self.assertRaisesRegex(ValueError, "Sound"):
            merge_sound_files([self.a, self.b], self.out)
        self.assertEqual(self.out.read_bytes(), b"existing")
