"""NiceGUI adapter for the Writer's Sketchbook reference implementation."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable

from nicegui import events, ui

from writer_sketchbook.domain import Clip, Placement
from writer_sketchbook.repository import SQLiteRepository
from writer_sketchbook.projects import Project, ProjectCatalog
from writer_sketchbook.session import WritingSession
from writer_sketchbook.theme import APP_CSS


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_ROOT / "data" / "writer_sketchbook.db"
PROJECTS_PATH = PROJECT_ROOT / "data" / "projects"


class Workspace(Enum):
    PROJECT = "Project"
    WRITE = "Write"
    SEQUENCE = "Sequence"
    LIBRARY = "Library"
    FINAL = "Sequence View"
    DRAFT = "Draft View"


WORKSPACE_SHORTCUTS = {
    0: Workspace.PROJECT,
    1: Workspace.WRITE,
    2: Workspace.SEQUENCE,
    3: Workspace.LIBRARY,
    4: Workspace.FINAL,
    5: Workspace.DRAFT,
}


@dataclass(slots=True)
class PageState:
    session: WritingSession
    repository: SQLiteRepository
    workspace: Workspace = Workspace.WRITE
    selected_placement_id: str | None = None
    selected_sequence_position: int | None = None
    selected_library_clip_id: str | None = None
    save_status: str = "Closed"
    project: Project | None = None
    project_panel: str = "menu"


def _control_button(
    label: str,
    on_click: Callable[[], None],
    *,
    disabled: bool = False,
    command: bool = False,
) -> None:
    classes = "workspace-button main-command" if command else "workspace-button"
    button = ui.button(label, on_click=on_click).props("flat no-caps").classes(classes)
    if disabled:
        button.props("disable")


def _write_workspace(
    state: PageState,
    start_new_chunk: Callable[[], None],
    begin_rename: Callable[[], None],
    finish_title: Callable[[], None],
) -> None:
    session = state.session
    clip = session.active_clip

    if clip is None:
        with ui.column().classes("workspace empty-workspace"):
            ui.label("No active chunk").classes("workspace-title")
            ui.label(
                "Open a project, then create or open a chunk."
                if state.project is None
                else "Choose New Chunk or open one from the Library."
            ).classes(
                "empty-message"
            )
            _control_button(
                "New chunk", start_new_chunk, disabled=state.project is None
            )
        return

    if session.capturing_title:
        with ui.column().classes("workspace title-capture"):
            ui.label("Name this chunk").classes("workspace-title")
            ui.label("Type the title, then press Enter").classes("title-instruction")
            title_input = ui.input(
                value=clip.title,
                placeholder="Chunk title",
                on_change=lambda event: session.update_title(event.value),
            ).props("autofocus borderless").classes("title-entry")
            title_input.on("keydown.enter", lambda: finish_title())
        return

    def update_body(event: events.ValueChangeEventArguments[str]) -> None:
        session.update_body(event.value)

    def save_body_on_blur(event: events.GenericEventArguments) -> None:
        session.update_body(str(event.args or ""))

    with ui.column().classes("workspace"):
        with ui.row().classes("writer-heading"):
            ui.label(clip.title).classes("workspace-title")
            with ui.row().classes("writer-actions"):
                _control_button("Rename", begin_rename)
        writer_pad = ui.textarea(
            value=clip.body,
            placeholder="Begin writing...",
            on_change=update_body,
        ).props("autofocus borderless debounce=1000").classes("writer-pad")
        with ui.row().classes("focus-screen"):
            ui.label(">").classes("focus-screen-prompt")
            ui.label(
                clip.body.split("\n")[-1] if clip.body else "Ready"
            ).classes("focus-screen-line")
        writer_pad.on(
            "blur",
            handler=save_body_on_blur,
            js_handler="""event => {
              const textarea = event.target?.matches?.('textarea')
                ? event.target
                : event.target?.querySelector?.('textarea');
              emit(textarea?.value ?? '');
            }""",
        )


def _project_workspace(
    state: PageState,
    projects: list[Project],
    begin_new: Callable[[], None],
    create_project: Callable[[str], None],
    begin_open: Callable[[], None],
    open_project: Callable[[Project], None],
    save_project: Callable[[], None],
    close_project: Callable[[], None],
    export_project: Callable[[], None],
    show_menu: Callable[[], None],
) -> None:
    with ui.column().classes("workspace project-workspace"):
        ui.label("Project").classes("workspace-title")

        if state.project_panel == "new":
            ui.label("New Project").classes("project-panel-title")
            name_input = ui.input(placeholder="Project name").props(
                "autofocus borderless"
            ).classes("project-name-entry")
            name_input.on(
                "keydown.enter",
                lambda: create_project(name_input.value or ""),
            )
            with ui.row().classes("workspace-controls"):
                _control_button(
                    "Create", lambda: create_project(name_input.value or "")
                )
                _control_button("Back", show_menu)
            return

        if state.project_panel == "open":
            ui.label("Open Project").classes("project-panel-title")
            if projects:
                with ui.column().classes("project-list"):
                    for project in projects:
                        _control_button(
                            project.name,
                            lambda selected=project: open_project(selected),
                        )
            else:
                ui.label("No saved projects").classes("empty-message")
            _control_button("Back", show_menu)
            return

        ui.label(
            state.project.name if state.project else "No project open"
        ).classes("project-status")
        with ui.column().classes("project-command-list"):
            _control_button("New", begin_new)
            _control_button("Open", begin_open)
            _control_button(
                "Save", save_project, disabled=state.project is None
            )
            _control_button(
                "Close", close_project, disabled=state.project is None
            )
            _control_button(
                "Export", export_project, disabled=state.project is None
            )


def _sequence_workspace(
    state: PageState,
    select_position: Callable[[int], None],
    open_selected: Callable[[], None],
    remove_selected: Callable[[], None],
    assign_clip: Callable[[str], None],
) -> None:
    session = state.session
    with ui.column().classes("workspace"):
        ui.label("12-Step Sequence").classes("workspace-title")
        if state.project is None:
            ui.label("Open a project to use its sequence.").classes("empty-message")
            return

        with ui.element("div").classes("sequence-step-grid"):
            for position in range(12):
                placement = session.placement_at(position)
                if placement is not None:
                    clip = session.clip_by_id(placement.clip_id)
                    title = clip.title if clip is not None else "Missing chunk"
                    classes = "sequence-step"
                    if position == state.selected_sequence_position:
                        classes += " selected"
                    ui.button(
                        f"{position + 1:02d}  {title}",
                        on_click=lambda selected=position: select_position(selected),
                    ).props("flat no-caps").classes(classes)
                else:
                    classes = "sequence-step empty"
                    if position == state.selected_sequence_position:
                        classes += " selected"
                    ui.button(
                        f"{position + 1:02d}  Empty",
                        on_click=lambda selected=position: select_position(selected),
                    ).props("flat no-caps").classes(classes)

        selected_placement = (
            session.placement_at(state.selected_sequence_position)
            if state.selected_sequence_position is not None
            else None
        )
        with ui.row().classes("workspace-controls sequence-controls"):
            _control_button("Open", open_selected, disabled=selected_placement is None)
            _control_button(
                "Clear Position",
                remove_selected,
                disabled=selected_placement is None,
            )

        ui.label(f"Project Chunks ({len(session.clips)})").classes(
            "workspace-title file-viewer-title"
        )
        if session.clips:
            with ui.element("div").classes("project-file-viewer"):
                for clip in session.clips:
                    classes = "project-file"
                    if clip.id == state.selected_library_clip_id:
                        classes += " selected"
                    ui.button(
                        clip.title or "Untitled",
                        on_click=lambda selected=clip.id: assign_clip(selected),
                    ).props("flat no-caps").classes(classes)
        else:
            ui.label("This project has no chunks yet.").classes("empty-message")


def _library_workspace(
    state: PageState,
    select_clip: Callable[[str], None],
) -> None:
    session = state.session
    with ui.column().classes("workspace library-workspace"):
        ui.label("Library").classes("workspace-title")
        if state.project is None:
            ui.label("Open a project to view its chunk files.").classes(
                "empty-message"
            )
            return
        if not session.clips:
            ui.label("This project has no chunk files.").classes("empty-message")
            return

        selected_clip = session.clip_by_id(state.selected_library_clip_id)
        if selected_clip is None:
            selected_clip = session.clips[0]

        with ui.element("div").classes("library-browser"):
            with ui.element("aside").classes("library-file-list"):
                ui.label(f"Chunks ({len(session.clips)})").classes(
                    "library-pane-title"
                )
                for clip in session.clips:
                    classes = "library-file"
                    if clip.id == selected_clip.id:
                        classes += " selected"
                    ui.button(
                        f"{clip.title or 'Untitled'}.txt",
                        on_click=lambda selected=clip.id: select_clip(selected),
                    ).props("flat no-caps").classes(classes)

            with ui.element("section").classes("library-preview"):
                with ui.row().classes("writer-heading library-preview-heading"):
                    ui.label(selected_clip.title).classes("workspace-title")
                    ui.label(
                        f"{len(selected_clip.body.split())} words"
                    ).classes("viewer-count")
                ui.label(selected_clip.body or "Empty chunk").classes(
                    "reading-column library-preview-body"
                    + (" empty-message" if not selected_clip.body else "")
                )


def _final_workspace(state: PageState) -> None:
    compiled_text = state.session.compiled_text()
    word_count = len(compiled_text.split())
    sequenced_clips = state.session.sequenced_clips()
    with ui.column().classes("workspace"):
        with ui.row().classes("writer-heading"):
            ui.label("Sequence Viewer").classes("workspace-title")
            ui.label(
                f"{len(sequenced_clips)} chunks / {word_count} words"
            ).classes("viewer-count")
        if not sequenced_clips:
            ui.label("The sequence is empty.").classes("empty-message")
            return
        with ui.column().classes("sequence-viewer"):
            for position, clip in enumerate(sequenced_clips, start=1):
                with ui.element("section").classes("viewer-section"):
                    ui.label(f"{position:02d}  {clip.title}").classes(
                        "viewer-section-title"
                    )
                    ui.label(clip.body or "Empty chunk").classes(
                        "reading-column viewer-section-body"
                        + (" empty-message" if not clip.body else "")
                    )


def _draft_workspace(state: PageState) -> None:
    compiled_text = state.session.compiled_text()
    word_count = len(compiled_text.split())
    with ui.column().classes("workspace"):
        with ui.row().classes("writer-heading"):
            ui.label("Draft View").classes("workspace-title")
            ui.label(f"{word_count} words").classes("viewer-count")
        if compiled_text:
            ui.label(compiled_text).classes("reading-column draft-page")
        else:
            ui.label("The sequence is empty.").classes("empty-message")


@ui.page("/")
def index() -> None:
    repository = SQLiteRepository(":memory:")
    project_catalog = ProjectCatalog(PROJECTS_PATH)
    session = WritingSession(repository)
    state = PageState(
        session=session,
        repository=repository,
        selected_library_clip_id=session.clips[0].id if session.clips else None,
    )
    ui.colors(
        primary="#858c78",
        secondary="#505651",
        accent="#858c78",
        dark="#191b1a",
    )
    ui.add_css(APP_CSS)
    ui.run_javascript(
        """
        if (!window.__writerSketchbookFocusLineInstalled) {
          document.addEventListener('input', event => {
            if (!event.target?.matches?.('.writer-pad textarea')) return;
            const lines = event.target.value.split('\\n');
            const focusLine = document.querySelector('.focus-screen-line');
            if (focusLine) focusLine.textContent = lines.at(-1) || ' ';
          }, true);
          window.__writerSketchbookFocusLineInstalled = true;
        }

        if (!window.__writerSketchbookConsoleInstalled) {
          const commands = () => [...document.querySelectorAll('.main-command')]
            .filter(button => !button.disabled && !button.classList.contains('disabled'));
          const consolePanel = () => document.querySelector('.main-menu-panel');

          document.addEventListener('focusin', event => {
            consolePanel()?.classList.toggle(
              'console-active',
              Boolean(event.target?.closest?.('.main-menu-panel')),
            );
          });

          document.addEventListener('keydown', event => {
            const buttons = commands();
            const index = buttons.indexOf(document.activeElement);

            if (event.key === 'Escape') {
              event.preventDefault();
              if (index >= 0) {
                const previous = window.__writerSketchbookPreviousFocus;
                if (previous?.isConnected) previous.focus();
                else document.querySelector('.writer-pad textarea')?.focus();
              } else if (buttons.length) {
                window.__writerSketchbookPreviousFocus = document.activeElement;
                buttons[0].focus();
              }
              return;
            }

            if (index >= 0 && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
              event.preventDefault();
              const offset = event.key === 'ArrowLeft' ? -1 : 1;
              buttons[(index + offset + buttons.length) % buttons.length].focus();
            }
          }, true);

          window.__writerSketchbookConsoleInstalled = true;
        }
        """
    )

    def refresh_all() -> None:
        render_header.refresh()
        render_main_menu.refresh()
        render_navigation.refresh()
        render_workspace.refresh()
        render_footer.refresh()

    def switch_workspace(workspace: Workspace) -> None:
        if state.session.capturing_title and workspace is not Workspace.WRITE:
            state.session.finish_title()
        state.workspace = workspace
        if workspace is Workspace.LIBRARY and state.session.clips:
            clip_ids = [clip.id for clip in state.session.clips]
            if state.selected_library_clip_id not in clip_ids:
                state.selected_library_clip_id = clip_ids[0]
        refresh_all()

    def start_new_chunk() -> None:
        if state.project is None:
            switch_workspace(Workspace.PROJECT)
            return
        clip = state.session.create_chunk()
        state.selected_library_clip_id = clip.id
        switch_workspace(Workspace.WRITE)

    def finish_title() -> None:
        state.session.finish_title()
        render_workspace.refresh()
        render_footer.refresh()

    def begin_rename() -> None:
        state.session.begin_rename()
        render_workspace.refresh()
        render_footer.refresh()

    def save_active_chunk() -> None:
        if state.session.capturing_title:
            state.session.finish_title()
        saved = state.session.save_active_clip()
        state.save_status = (
            f"Saved: {state.session.active_clip.title}"
            if saved and state.session.active_clip is not None
            else "Nothing to save"
        )
        render_header.refresh()
        render_workspace.refresh()
        render_footer.refresh()

    def open_library() -> None:
        switch_workspace(Workspace.LIBRARY)

    def close_active_chunk() -> None:
        clip = state.session.active_clip
        if clip is not None:
            state.session.close_active_clip()
            state.save_status = f"Closed: {clip.title}"
        switch_workspace(Workspace.LIBRARY)

    def export_sequence() -> None:
        compiled_text = state.session.compiled_text()
        if not compiled_text:
            state.save_status = "Nothing to export"
            render_header.refresh()
            return
        ui.download.content(
            compiled_text,
            filename="writer-sketchbook.txt",
            media_type="text/plain; charset=utf-8",
        )
        state.save_status = "Exported: writer-sketchbook.txt"
        render_header.refresh()

    def show_project_menu() -> None:
        state.project_panel = "menu"
        render_workspace.refresh()

    def begin_new_project() -> None:
        state.project_panel = "new"
        render_workspace.refresh()

    def create_project(name: str) -> None:
        project = project_catalog.create(name)
        state.repository.close()
        state.repository = SQLiteRepository(project_catalog.database_path(project))
        state.session = WritingSession(state.repository)
        state.project = project
        state.selected_library_clip_id = None
        state.selected_placement_id = None
        state.selected_sequence_position = None
        state.project_panel = "menu"
        state.save_status = f"Project: {project.name}"
        refresh_all()

    def begin_open_project() -> None:
        state.project_panel = "open"
        render_workspace.refresh()

    def open_project(project: Project) -> None:
        state.repository.close()
        state.repository = SQLiteRepository(project_catalog.database_path(project))
        state.session = WritingSession(state.repository)
        state.project = project
        state.selected_library_clip_id = (
            state.session.clips[0].id if state.session.clips else None
        )
        state.selected_placement_id = (
            None
        )
        state.selected_sequence_position = None
        state.project_panel = "menu"
        state.save_status = f"Project: {project.name}"
        refresh_all()

    def save_project() -> None:
        if state.project is None:
            return
        project_catalog.save(state.project)
        state.session.save_active_clip()
        state.save_status = f"Saved project: {state.project.name}"
        render_header.refresh()

    def close_project() -> None:
        if state.project is None:
            return
        project_name = state.project.name
        project_catalog.save(state.project)
        state.session.close_active_clip()
        state.repository.close()
        state.repository = SQLiteRepository(":memory:")
        state.session = WritingSession(state.repository)
        state.project = None
        state.selected_library_clip_id = None
        state.selected_placement_id = None
        state.selected_sequence_position = None
        state.project_panel = "menu"
        state.save_status = f"Closed: {project_name}"
        refresh_all()

    def export_project() -> None:
        export_sequence()

    def open_clip(clip_id: str) -> None:
        state.session.open_clip(clip_id)
        switch_workspace(Workspace.WRITE)

    def select_sequence_position(position: int) -> None:
        state.selected_sequence_position = position
        placement = state.session.placement_at(position)
        state.selected_placement_id = placement.id if placement is not None else None
        render_workspace.refresh()

    def open_selected_placement() -> None:
        placement = (
            state.session.placement_at(state.selected_sequence_position)
            if state.selected_sequence_position is not None
            else None
        )
        if placement is not None:
            open_clip(placement.clip_id)

    def remove_selected_placement() -> None:
        if state.selected_sequence_position is None:
            return
        placement = state.session.placement_at(state.selected_sequence_position)
        if placement is None:
            return
        state.session.remove_placement(placement.id)
        state.selected_placement_id = None
        state.save_status = "Removed from sequence"
        render_header.refresh()
        render_main_menu.refresh()
        render_workspace.refresh()

    def select_library_clip(clip_id: str) -> None:
        state.selected_library_clip_id = clip_id
        render_workspace.refresh()

    def assign_sequence_clip(clip_id: str) -> None:
        state.selected_library_clip_id = clip_id
        if state.selected_sequence_position is None:
            state.save_status = "Select a sequence position first"
            render_header.refresh()
            render_workspace.refresh()
            return
        placement = state.session.assign_to_sequence(
            state.selected_sequence_position,
            clip_id,
        )
        state.selected_placement_id = placement.id
        state.save_status = (
            f"Position {state.selected_sequence_position + 1:02d} assigned"
        )
        render_header.refresh()
        render_workspace.refresh()

    @ui.refreshable
    def render_header() -> None:
        with ui.row().classes("app-header"):
            ui.label("Writer's Sketchbook").classes("workspace-title")
            ui.label(state.save_status).classes("save-status")

    @ui.refreshable
    def render_main_menu() -> None:
        with ui.element("nav").classes("main-menu-panel"):
            ui.label("Command").classes("main-menu-title")
            with ui.row().classes("main-menu-actions"):
                if state.workspace is Workspace.PROJECT:
                    return
                _control_button(
                    "New Chunk",
                    start_new_chunk,
                    disabled=state.project is None,
                    command=True,
                )
                _control_button(
                    "Open Chunk",
                    open_library,
                    disabled=state.project is None,
                    command=True,
                )
                _control_button(
                    "Save Chunk",
                    save_active_chunk,
                    disabled=state.session.active_clip is None,
                    command=True,
                )
                _control_button(
                    "Close Chunk",
                    close_active_chunk,
                    disabled=state.session.active_clip is None,
                    command=True,
                )
                _control_button(
                    "Export",
                    export_sequence,
                    disabled=not bool(state.session.compiled_text()),
                    command=True,
                )

    @ui.refreshable
    def render_navigation() -> None:
        with ui.row().classes("workspace-nav"):
            for workspace in WORKSPACE_SHORTCUTS.values():
                classes = "workspace-button"
                if workspace is state.workspace:
                    classes += " active"
                ui.button(
                    workspace.value,
                    on_click=lambda selected=workspace: switch_workspace(selected),
                ).props("flat no-caps").classes(classes)

    @ui.refreshable
    def render_workspace() -> None:
        if state.workspace is Workspace.PROJECT:
            _project_workspace(
                state,
                project_catalog.list(),
                begin_new_project,
                create_project,
                begin_open_project,
                open_project,
                save_project,
                close_project,
                export_project,
                show_project_menu,
            )
        elif state.workspace is Workspace.WRITE:
            _write_workspace(
                state,
                start_new_chunk,
                begin_rename,
                finish_title,
            )
        elif state.workspace is Workspace.SEQUENCE:
            _sequence_workspace(
                state,
                select_sequence_position,
                open_selected_placement,
                remove_selected_placement,
                assign_sequence_clip,
            )
        elif state.workspace is Workspace.LIBRARY:
            _library_workspace(
                state,
                select_library_clip,
            )
        elif state.workspace is Workspace.FINAL:
            _final_workspace(state)
        else:
            _draft_workspace(state)

    @ui.refreshable
    def render_footer() -> None:
        with ui.row().classes("app-footer"):
            ui.label(f"Mode: {state.workspace.value}")
            ui.label("Esc command / arrows move / Enter choose / Esc return")

    with ui.column().classes("app-shell"):
        render_header()
        render_navigation()
        render_workspace()
        render_main_menu()
        render_footer()


def run() -> None:
    """Run the development server on the local network."""

    ui.run(
        host="0.0.0.0",
        port=8081,
        title="Writer's Sketchbook",
        reconnect_timeout=60.0,
        message_history_length=10_000,
        reload=False,
    )
