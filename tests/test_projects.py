"""Project catalog tests."""

import tempfile
import unittest
from pathlib import Path

from writer_sketchbook.projects import ProjectCatalog


class ProjectCatalogTests(unittest.TestCase):
    def test_project_is_saved_in_its_own_named_folder(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            catalog = ProjectCatalog(Path(directory))

            created = catalog.create("Poetry Book")
            loaded = catalog.list()

            self.assertTrue(created.folder.startswith("poetry-book__"))
            self.assertEqual(loaded, [created])
            self.assertTrue(
                (Path(directory) / created.folder / "project.json").is_file()
            )
            self.assertEqual(
                catalog.database_path(created),
                Path(directory) / created.folder / "project.db",
            )


if __name__ == "__main__":
    unittest.main()
