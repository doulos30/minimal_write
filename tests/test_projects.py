"""Project catalog tests."""

import tempfile
import unittest
from pathlib import Path

from writer_sketchbook.projects import Project, ProjectCatalog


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

    def test_delete_removes_only_the_selected_project_folder(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            catalog = ProjectCatalog(Path(directory))
            deleted = catalog.create("Delete Me")
            retained = catalog.create("Keep Me")
            database = catalog.database_path(deleted)
            database.write_text("project data", encoding="utf-8")

            self.assertTrue(catalog.delete(deleted))

            self.assertFalse((Path(directory) / deleted.folder).exists())
            self.assertTrue((Path(directory) / retained.folder).is_dir())
            self.assertEqual(catalog.list(), [retained])

    def test_delete_rejects_a_project_folder_outside_the_catalog(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "projects"
            catalog = ProjectCatalog(root)
            outside = Path(directory) / "outside"
            outside.mkdir()
            (outside / "project.json").write_text("{}", encoding="utf-8")
            unsafe = Project(id="unsafe", name="Unsafe", folder="../outside")

            self.assertFalse(catalog.delete(unsafe))
            self.assertTrue(outside.is_dir())


if __name__ == "__main__":
    unittest.main()
