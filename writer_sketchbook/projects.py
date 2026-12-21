"""Small, local project catalog backed by one folder per project."""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import uuid4


@dataclass(slots=True)
class Project:
    id: str
    name: str
    folder: str


class ProjectCatalog:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def create(self, name: str) -> Project:
        clean_name = name.strip() or "Untitled Project"
        project_id = uuid4().hex
        slug = re.sub(r"[^a-z0-9]+", "-", clean_name.lower()).strip("-")
        folder = f"{slug or 'project'}__{project_id[:8]}"
        project = Project(id=project_id, name=clean_name, folder=folder)
        project_directory = self.root / folder
        project_directory.mkdir(parents=True, exist_ok=False)
        for child in ("chunks", "sequences", "exports"):
            (project_directory / child).mkdir()
        self.save(project)
        return project

    def database_path(self, project: Project) -> Path:
        return self.root / project.folder / "project.db"

    def list(self) -> list[Project]:
        projects: list[Project] = []
        for manifest in self.root.glob("*/project.json"):
            try:
                data = json.loads(manifest.read_text(encoding="utf-8"))
                projects.append(Project(**data))
            except (OSError, ValueError, TypeError):
                continue
        return sorted(projects, key=lambda project: project.name.casefold())

    def save(self, project: Project) -> None:
        project_directory = self.root / project.folder
        project_directory.mkdir(parents=True, exist_ok=True)
        manifest = project_directory / "project.json"
        temporary = project_directory / "project.json.tmp"
        temporary.write_text(
            json.dumps(asdict(project), indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(manifest)

    def delete(self, project: Project) -> bool:
        """Permanently remove one cataloged project and all of its local files."""
        root = self.root.resolve()
        project_directory = (root / project.folder).resolve()
        if project_directory.parent != root or not project_directory.is_dir():
            return False

        manifest = project_directory / "project.json"
        try:
            saved_project = Project(**json.loads(manifest.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            return False
        if saved_project.id != project.id or saved_project.folder != project.folder:
            return False

        shutil.rmtree(project_directory)
        return True
