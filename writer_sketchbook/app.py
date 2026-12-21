"""NiceGUI adapter for the Writer's Sketchbook reference implementation."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Callable

from nicegui import events, ui

from writer_sketchbook.domain import Clip, Placement
from writer_sketchbook.repository import SQLiteRepository
from writer_sketchbook.projects import Project, ProjectCatalog
from writer_sketchbook.preferences import (
    HEX_COLOR,
    AppearancePreferences,
    PreferenceStore,
    ThemeStore,
)
from writer_sketchbook.session import WritingSession
from writer_sketchbook.theme import APP_CSS


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_ROOT / "data" / "writer_sketchbook.db"
PROJECTS_PATH = PROJECT_ROOT / "data" / "projects"
PREFERENCES_PATH = PROJECT_ROOT / "data" / "preferences.json"
THEMES_PATH = PROJECT_ROOT / "data" / "themes.json"
FONT_FAMILIES = {
    "serif": 'Georgia, "Times New Roman", serif',
    "sans": 'Arial, Helvetica, sans-serif',
    "monospace": '"Courier New", Courier, monospace',
    "system": 'system-ui, -apple-system, "Segoe UI", sans-serif',
}
FOCUS_BASE_COLUMNS = 80


def _display_timestamp(value: str) -> str:
    try:
        timestamp = datetime.fromisoformat(value).astimezone()
    except ValueError:
        return value
    return timestamp.strftime("%b %d, %Y, %I:%M %p")


class Workspace(Enum):
    PROJECT = "Project"
    WRITE = "Write"
    LIBRARY = "Library"
    PAGES = "Pages"
    SEQUENCE = "Sequence"
    PAGE_SEQUENCE = "Page Sequence"
    FINAL = "Sequence View"
    DRAFT = "Draft View"
    PREFERENCES = "Preferences"


WORKSPACE_SHORTCUTS = {
    0: Workspace.PROJECT,
    1: Workspace.WRITE,
    2: Workspace.LIBRARY,
    3: Workspace.PAGES,
    4: Workspace.SEQUENCE,
    5: Workspace.PAGE_SEQUENCE,
    6: Workspace.FINAL,
    7: Workspace.DRAFT,
    8: Workspace.PREFERENCES,
}


@dataclass(slots=True)
class PageState:
    session: WritingSession
    repository: SQLiteRepository
    workspace: Workspace = Workspace.WRITE
    selected_placement_id: str | None = None
    selected_sequence_position: int | None = None
    selected_library_clip_id: str | None = None
    selected_page_id: str | None = None
    selected_page_position: int | None = None
    page_panel: str = "list"
    naming_sequence_page: bool = False
    save_status: str = "Closed"
    project: Project | None = None
    project_panel: str = "menu"
    active_theme_name: str = "Custom"
    workspace_history: list[Workspace] = field(default_factory=list)


def _control_button(
    label: str,
    on_click: Callable[[], None],
    *,
    disabled: bool = False,
    command: bool = False,
) -> ui.button:
    classes = "workspace-button main-command" if command else "workspace-button"
    button = ui.button(label, on_click=on_click).props("flat no-caps").classes(classes)
    if disabled:
        button.props("disable")
    return button


def _write_workspace(
    state: PageState,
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
        ui.run_javascript(
            """
            requestAnimationFrame(() => {
              window.__writerSketchbookSyncFocusLine?.();
            });
            """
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
    delete_project: Callable[[], None],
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
                _control_button("Back", show_menu).classes("project-back-command")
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
            _control_button("Back", show_menu).classes("project-back-command")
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
                "Delete", delete_project, disabled=state.project is None
            )
            _control_button(
                "Export", export_project, disabled=state.project is None
            )


def _sequence_workspace(
    state: PageState,
    select_position: Callable[[int, bool], None],
    open_selected: Callable[[], None],
    remove_selected: Callable[[], None],
    remove_position: Callable[[int], None],
    clear_sequence: Callable[[], None],
    assign_clip: Callable[[str], None],
    finish_name: Callable[[str], None],
    cancel_name: Callable[[], None],
) -> None:
    session = state.session
    page = session.active_page
    with ui.column().classes("workspace"):
        with ui.row().classes("writer-heading"):
            ui.label("12-Step Sequence").classes("workspace-title")
            if state.project is not None and page is not None:
                ui.label(page.title).classes("project-status")
        if state.project is None:
            ui.label("Open a project to use its sequence.").classes("empty-message")
            return
        if page is None:
            ui.label("Create a page in Pages to use its sequence.").classes("empty-message")
            return

        if state.naming_sequence_page:
            ui.label("Name this page").classes("project-panel-title")
            name = ui.input(value=page.title).props(
                "autofocus borderless"
            ).classes("project-name-entry")
            name.on("keydown.enter", lambda: finish_name(name.value or ""))
            with ui.row().classes("workspace-controls"):
                _control_button("Save Name", lambda: finish_name(name.value or ""))
                _control_button("Cancel", cancel_name)
            return

        with ui.element("div").classes("sequence-step-grid"):
            for position in range(12):
                placement = session.placement_at(position)
                if placement is not None:
                    clip = session.clip_by_id(placement.clip_id)
                    title = clip.title if clip is not None else "Missing chunk"
                    classes = "sequence-step"
                else:
                    title = "Empty"
                    classes = "sequence-step empty"
                if position == state.selected_sequence_position:
                    classes += " selected"
                step = ui.button(
                    f"{position + 1:02d}  {title}",
                    on_click=lambda selected=position: select_position(selected, False),
                ).props("flat no-caps").classes(classes)
                step.on(
                    "keydown.enter.prevent.stop",
                    lambda selected=position: select_position(selected, True),
                    js_handler="event => { if (!event.repeat) emit(); }",
                )
                step.on(
                    "keydown.delete.prevent.stop",
                    lambda selected=position: remove_position(selected),
                    js_handler="event => { if (!event.repeat) emit(); }",
                )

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
            _control_button(
                "Clear Sequence",
                clear_sequence,
                disabled=not bool(session.placements),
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
                    file_button = ui.button(
                        clip.title or "Untitled",
                        on_click=lambda selected=clip.id: assign_clip(selected),
                    ).props("flat no-caps").classes(classes)
                    file_button.on(
                        "keydown.enter.prevent.stop",
                        lambda selected=clip.id: assign_clip(selected),
                        js_handler="event => { if (!event.repeat) emit(); }",
                    )
        else:
            ui.label("This project has no chunks yet.").classes("empty-message")


def _pages_workspace(
    state: PageState,
    open_page: Callable[[str], None],
    finish_name: Callable[[str], None],
    cancel_name: Callable[[], None],
) -> None:
    session = state.session
    with ui.column().classes("workspace"):
        ui.label("Pages").classes("workspace-title")
        if state.project is None:
            ui.label("Open a project to manage its pages.").classes("empty-message")
            return
        selected = session.page_by_id(state.selected_page_id) or session.active_page
        state.selected_page_id = selected.id if selected is not None else None

        if state.page_panel != "list":
            ui.label("Name new page" if state.page_panel == "new" else "Rename page").classes(
                "project-panel-title"
            )
            name = ui.input(
                value="" if state.page_panel == "new" or selected is None else selected.title,
                placeholder=f"Page {len(session.pages) + 1}",
            ).props("autofocus borderless").classes("project-name-entry")
            name.on("keydown.enter", lambda: finish_name(name.value or ""))
            with ui.row().classes("workspace-controls"):
                _control_button("Save Name", lambda: finish_name(name.value or ""))
                _control_button("Back", cancel_name)
            return

        if selected is None:
            ui.label("No saved pages. Use New Page to create one.").classes("empty-message")
            return

        buttons: dict[str, ui.button] = {}

        def select_page(page_id: str) -> None:
            previous = buttons.get(state.selected_page_id)
            if previous is not None:
                previous.classes(remove="selected")
            state.selected_page_id = page_id
            buttons[page_id].classes(add="selected")

        def edit_page(page_id: str) -> None:
            state.selected_page_id = page_id
            open_page(page_id)

        with ui.column().classes("page-library-list"):
            for page in session.pages:
                classes = "library-file page-library-file"
                if page.id == selected.id:
                    classes += " selected"
                button = ui.button(
                    f"{page.title} · {len(page.placements)}/12",
                    on_click=lambda page_id=page.id: select_page(page_id),
                ).props("flat no-caps").classes(classes)
                buttons[page.id] = button
                button.on(
                    "keydown.enter.prevent.stop",
                    lambda page_id=page.id: edit_page(page_id),
                    js_handler="event => { if (!event.repeat) emit(); }",
                )
        ui.run_javascript(
            """
            requestAnimationFrame(() => {
              if (document.querySelector('.main-menu-panel.menu-open')) return;
              document.querySelector('.page-library-file.selected')?.focus();
            });
            """
        )


def _page_sequence_workspace(
    state: PageState,
    select_position: Callable[[int, bool], None],
    open_selected: Callable[[], None],
    clear_selected: Callable[[], None],
    assign_page: Callable[[str], None],
) -> None:
    session = state.session
    with ui.column().classes("workspace"):
        with ui.row().classes("writer-heading"):
            ui.label("Page Sequence").classes("workspace-title")
            if state.project is not None:
                ui.label(f"{len(session.manuscript)}/100 positions").classes("viewer-count")
        if state.project is None:
            ui.label("Open a project to arrange its pages.").classes("empty-message")
            return
        with ui.element("div").classes("page-sequence-browser"):
            with ui.column().classes("page-sequence-pane"):
                ui.label("Page Positions").classes("workspace-title file-viewer-title")
                with ui.element("div").classes("sequence-step-grid page-sequence-list"):
                    for position in range(100):
                        page = session.page_by_id(session.manuscript.get(position))
                        classes = "sequence-step page-sequence-step"
                        if page is None:
                            classes += " empty"
                        if position == state.selected_page_position:
                            classes += " selected"
                        button = ui.button(
                            f"{position + 1:03d}  {page.title if page else '—'}",
                            on_click=lambda selected=position: select_position(selected, False),
                        ).props("flat no-caps").classes(classes)
                        button.on(
                            "keydown.enter.prevent.stop",
                            lambda selected=position: select_position(selected, True),
                            js_handler="event => { if (!event.repeat) emit(); }",
                        )
                occupied = state.selected_page_position in session.manuscript
                with ui.row().classes("workspace-controls"):
                    _control_button("Open Page", open_selected, disabled=not occupied)
                    _control_button("Clear Position", clear_selected, disabled=not occupied)
            with ui.column().classes("page-sequence-pane"):
                ui.label(f"Saved Pages ({len(session.pages)})").classes(
                    "workspace-title file-viewer-title"
                )
                with ui.element("div").classes("project-file-viewer page-source-list"):
                    if not session.pages:
                        ui.label("No saved pages").classes("empty-message")
                    for page in session.pages:
                        classes = "project-file"
                        if page.id == state.selected_page_id:
                            classes += " selected"
                        button = ui.button(
                            page.title,
                            on_click=lambda page_id=page.id: assign_page(page_id),
                        ).props("flat no-caps").classes(classes)
                        button.on(
                            "keydown.enter.prevent.stop",
                            lambda page_id=page.id: assign_page(page_id),
                            js_handler="event => { if (!event.repeat) emit(); }",
                        )


def _library_workspace(state: PageState, open_clip: Callable[[str], None]) -> None:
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
        state.selected_library_clip_id = selected_clip.id
        file_buttons: dict[str, ui.button] = {}

        def open_library_clip(clip_id: str) -> None:
            state.selected_library_clip_id = clip_id
            open_clip(clip_id)

        def select_clip(clip_id: str) -> None:
            selected = session.clip_by_id(clip_id)
            if selected is None:
                return
            previous = file_buttons.get(state.selected_library_clip_id)
            if previous is not None:
                previous.classes(remove="selected")
            state.selected_library_clip_id = clip_id
            file_buttons[clip_id].classes(add="selected")
            preview_title.set_text(selected.title)
            preview_count.set_text(f"{len(selected.body.split())} words")
            preview_body.set_text(selected.body or "Empty chunk")
            preview_body.classes(
                add="empty-message" if not selected.body else None,
                remove="empty-message" if selected.body else None,
            )
            ui.run_javascript(
                "document.querySelector('.library-preview-body').scrollTop = 0;"
            )

        with ui.element("div").classes("library-browser"):
            with ui.element("aside").classes("library-file-list"):
                ui.label(f"Chunks ({len(session.clips)})").classes(
                    "library-pane-title"
                )
                for clip in session.clips:
                    classes = "library-file"
                    if clip.id == selected_clip.id:
                        classes += " selected"
                    file_buttons[clip.id] = ui.button(
                        f"{clip.title or 'Untitled'}.txt",
                        on_click=lambda selected=clip.id: select_clip(selected),
                    ).props("flat no-caps").classes(classes)
                    file_buttons[clip.id].on(
                        "keydown.enter.prevent.stop",
                        lambda selected=clip.id: open_library_clip(selected),
                        js_handler="event => { if (!event.repeat) emit(); }",
                    )

            with ui.element("section").classes("library-preview"):
                with ui.row().classes("writer-heading library-preview-heading"):
                    preview_title = ui.label(selected_clip.title).classes("workspace-title")
                    preview_count = ui.label(
                        f"{len(selected_clip.body.split())} words"
                    ).classes("viewer-count")
                preview_body = ui.label(selected_clip.body or "Empty chunk").classes(
                    "reading-column library-preview-body"
                    + (" empty-message" if not selected_clip.body else "")
                )
        ui.run_javascript(
            """
            requestAnimationFrame(() => {
              if (document.querySelector('.main-menu-panel.menu-open')) return;
              document.querySelector('.library-file.selected')?.focus();
            });
            """
        )


def _final_workspace(state: PageState, export_sequence: Callable[[], None]) -> None:
    compiled_text = state.session.compiled_text()
    word_count = len(compiled_text.split())
    sequenced_clips = state.session.sequenced_clips()
    with ui.column().classes("workspace"):
        with ui.row().classes("writer-heading"):
            ui.label("Sequence Viewer").classes("workspace-title")
            with ui.row().classes("writer-actions"):
                ui.label(
                    f"{len(sequenced_clips)} chunks / {word_count} words"
                ).classes("viewer-count")
                _control_button(
                    "Export", export_sequence, disabled=not bool(compiled_text)
                )
        if state.project is None or not state.session.manuscript:
            ui.label("The page sequence is empty.").classes("empty-message")
            return
        with ui.column().props(
            'tabindex=0 role=region aria-label="Sequence text"'
        ).classes("sequence-viewer"):
            for position, page_id in sorted(state.session.manuscript.items()):
                page = state.session.page_by_id(page_id)
                if page is None:
                    continue
                ui.label(f"{position + 1:03d}  {page.title}").classes("viewer-page-title")
                clips = state.session.page_clips(page)
                if not clips:
                    ui.label("Empty page").classes("empty-message")
                for chunk_position, clip in enumerate(clips, start=1):
                    with ui.element("section").classes("viewer-section"):
                        ui.label(
                            f"{chunk_position:02d}  {clip.title} · "
                            f"{_display_timestamp(clip.created_at)}"
                        ).classes(
                            "viewer-section-title"
                        )
                        ui.label(clip.body or "Empty chunk").classes(
                            "reading-column viewer-section-body"
                            + (" empty-message" if not clip.body else "")
                        )


def _draft_workspace(state: PageState, export_sequence: Callable[[], None]) -> None:
    compiled_text = state.session.compiled_text()
    word_count = len(compiled_text.split())
    with ui.column().classes("workspace"):
        with ui.row().classes("writer-heading"):
            ui.label("Draft View").classes("workspace-title")
            with ui.row().classes("writer-actions"):
                ui.label(f"{word_count} words").classes("viewer-count")
                _control_button(
                    "Export", export_sequence, disabled=not bool(compiled_text)
                )
        if compiled_text:
            ui.label(compiled_text).props(
                'tabindex=0 role=region aria-label="Draft text"'
            ).classes("reading-column draft-page")
        else:
            ui.label("The sequence is empty.").classes("empty-message")


def _preferences_workspace(
    preferences: AppearancePreferences,
    theme_names: list[str],
    active_theme_name: str,
    apply_theme: Callable[[str], None],
    save_theme: Callable[[str], None],
    set_toolbar_color: Callable[[str], None],
    set_toolbar_intensity: Callable[[int], None],
    set_interface_font_family: Callable[[str], None],
    set_interface_font_size: Callable[[int], None],
    set_background: Callable[[str], None],
    set_backlight: Callable[[str], None],
    set_intensity: Callable[[int], None],
    set_font_family: Callable[[str], None],
    set_font_size: Callable[[int], None],
    set_focus_screen_zoom: Callable[[float], None],
    set_focus_screen_lines: Callable[[int], None],
    set_focus_screen_panel_intensity: Callable[[int], None],
    restore_defaults: Callable[[], None],
) -> None:
    focus_columns = max(
        1,
        int(FOCUS_BASE_COLUMNS / preferences.focus_screen_zoom),
    )
    focus_capacity = focus_columns * preferences.focus_screen_lines
    with ui.column().classes("workspace preferences-workspace"):
        ui.label("Preferences").classes("workspace-title")
        with ui.column().classes("preferences-panel"):
            ui.label("Theme").classes("preference-section-title")
            with ui.element("div").classes("theme-controls"):
                ui.select(
                    ["Custom", *theme_names],
                    label="Current theme",
                    value=active_theme_name,
                    on_change=lambda event: apply_theme(event.value),
                ).classes("preference-control")
                theme_name_input = ui.input(
                    label="Save current settings as",
                    placeholder="Theme name",
                ).props("borderless").classes("preference-control theme-name-entry")
                _control_button(
                    "Save Theme",
                    lambda: save_theme(theme_name_input.value or ""),
                )

            ui.separator().classes("preference-separator")
            ui.label("Interface / Toolbar").classes("preference-section-title")
            with ui.element("div").classes("preference-grid"):
                ui.color_input(
                    "Toolbar color",
                    value=preferences.toolbar_color,
                    on_change=lambda event: set_toolbar_color(event.value),
                    preview=True,
                ).classes("preference-control")
                ui.select(
                    ["Serif", "Sans", "Monospace", "System"],
                    label="Interface font",
                    value=preferences.interface_font_family.title(),
                    on_change=lambda event: set_interface_font_family(
                        event.value.lower()
                    ),
                ).classes("preference-control")

            ui.label(
                f"Toolbar intensity: {preferences.toolbar_intensity}%"
            ).classes("preference-label")
            toolbar_intensity_slider = ui.slider(
                min=0,
                max=100,
                value=preferences.toolbar_intensity,
            ).props("label")
            toolbar_intensity_slider.on(
                "change", lambda event: set_toolbar_intensity(int(event.args))
            )
            ui.label(
                f"Interface font size: {preferences.interface_font_size}px"
            ).classes("preference-label")
            interface_font_slider = ui.slider(
                min=12,
                max=22,
                value=preferences.interface_font_size,
            ).props("label")
            interface_font_slider.on(
                "change", lambda event: set_interface_font_size(int(event.args))
            )

            ui.separator().classes("preference-separator")
            ui.label("Writing Workspace").classes("preference-section-title")
            with ui.element("div").classes("preference-grid"):
                ui.color_input(
                    "Background color",
                    value=preferences.background_color,
                    on_change=lambda event: set_background(event.value),
                    preview=True,
                ).classes("preference-control")
                ui.color_input(
                    "Backlight color",
                    value=preferences.backlight_color,
                    on_change=lambda event: set_backlight(event.value),
                    preview=True,
                ).classes("preference-control")

            ui.label(
                f"Workspace backlight: {preferences.backlight_intensity}%"
            ).classes("preference-label")
            intensity_slider = ui.slider(
                min=0,
                max=100,
                value=preferences.backlight_intensity,
            ).props("label")
            intensity_slider.on(
                "change", lambda event: set_intensity(int(event.args))
            )

            with ui.element("div").classes("preference-grid"):
                ui.select(
                    ["Serif", "Sans", "Monospace", "System"],
                    label="Font family",
                    value=preferences.font_family.title(),
                    on_change=lambda event: set_font_family(event.value.lower()),
                ).classes("preference-control")
                with ui.column().classes("preference-control font-size-control"):
                    ui.label(f"Font size: {preferences.font_size}px").classes(
                        "preference-label"
                    )
                    font_slider = ui.slider(
                        min=14,
                        max=32,
                        value=preferences.font_size,
                    ).props("label")
                    font_slider.on(
                        "change", lambda event: set_font_size(int(event.args))
                    )

            ui.label("Focus Viewer").classes("preference-section-title")
            ui.label(
                f"Focus screen zoom: {preferences.focus_screen_zoom:.1f}×"
            ).classes("preference-label")
            focus_zoom_slider = ui.slider(
                min=1.0,
                max=2.5,
                step=0.1,
                value=preferences.focus_screen_zoom,
            ).props("label")
            focus_zoom_slider.on(
                "change",
                lambda event: set_focus_screen_zoom(float(event.args)),
            )
            ui.label(
                f"LCD rows: {preferences.focus_screen_lines}"
            ).classes("preference-label")
            focus_lines_slider = ui.slider(
                min=1,
                max=4,
                step=1,
                value=preferences.focus_screen_lines,
            ).props("label")
            focus_lines_slider.on(
                "change",
                lambda event: set_focus_screen_lines(int(event.args)),
            )
            ui.label(
                "LCD panel intensity: "
                f"{preferences.focus_screen_panel_intensity}%"
            ).classes("preference-label")
            focus_panel_slider = ui.slider(
                min=0,
                max=100,
                value=preferences.focus_screen_panel_intensity,
            ).props("label")
            focus_panel_slider.on(
                "change",
                lambda event: set_focus_screen_panel_intensity(int(event.args)),
            )
            with ui.element("div").classes("focus-capacity-grid"):
                with ui.column().classes("focus-capacity-item"):
                    ui.label("Columns").classes("preference-label")
                    ui.label(str(focus_columns)).classes("focus-capacity-value")
                with ui.column().classes("focus-capacity-item"):
                    ui.label("Total character capacity").classes(
                        "preference-label"
                    )
                    ui.label(str(focus_capacity)).classes("focus-capacity-value")
            ui.label(
                f"Simulated LCD · {focus_columns} columns × "
                f"{preferences.focus_screen_lines} rows"
            ).classes("focus-capacity-summary")

            with ui.element("div").classes("appearance-preview"):
                ui.label("Project  Write  Library  Sequence").classes(
                    "appearance-preview-toolbar"
                )
                ui.label("Live Preview").classes("appearance-preview-title")
                ui.label(
                    "The writer chooses the page, the light, and the type."
                ).classes("appearance-preview-text")
                ui.label(
                    "Command   New   Open   Save        Mode: Write"
                ).classes("appearance-preview-footer")

            _control_button("Restore Defaults", restore_defaults)


@ui.page("/")
def index() -> None:
    repository = SQLiteRepository(":memory:")
    project_catalog = ProjectCatalog(PROJECTS_PATH)
    preference_store = PreferenceStore(PREFERENCES_PATH)
    theme_store = ThemeStore(THEMES_PATH)
    appearance = preference_store.load()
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

    def apply_appearance() -> None:
        font_family = FONT_FAMILIES[appearance.font_family]
        interface_font_family = FONT_FAMILIES[appearance.interface_font_family]
        ui.run_javascript(
            f"""
            const root = document.documentElement.style;
            root.setProperty('--paper', {json.dumps(appearance.background_color)});
            root.setProperty('--backlight-color', {json.dumps(appearance.backlight_color)});
            root.setProperty('--backlight-intensity', {json.dumps(f'{appearance.backlight_intensity}%')});
            root.setProperty('--writer-font-family', {json.dumps(font_family)});
            root.setProperty('--writer-font-size', {json.dumps(f'{appearance.font_size}px')});
            root.setProperty('--focus-screen-font-size', {json.dumps(f'{appearance.font_size * appearance.focus_screen_zoom:.1f}px')});
            root.setProperty('--focus-screen-zoom', {json.dumps(str(appearance.focus_screen_zoom))});
            root.setProperty('--focus-screen-lines', {json.dumps(str(appearance.focus_screen_lines))});
            root.setProperty('--focus-screen-panel-intensity', {json.dumps(f'{appearance.focus_screen_panel_intensity}%')});
            root.setProperty('--toolbar-color', {json.dumps(appearance.toolbar_color)});
            root.setProperty('--toolbar-intensity', {json.dumps(f'{appearance.toolbar_intensity}%')});
            root.setProperty('--interface-font-family', {json.dumps(interface_font_family)});
            root.setProperty('--interface-font-size', {json.dumps(f'{appearance.interface_font_size}px')});
            """
        )

    apply_appearance()
    ui.run_javascript(
        """
        if (!window.__writerSketchbookFocusLineInstalled) {
          window.__writerSketchbookSyncFocusLine = () => {
            const textarea = document.querySelector('.writer-pad textarea');
            const focusLine = document.querySelector('.focus-screen-line');
            if (!textarea || !focusLine) return;

            const value = textarea.value;
            const caret = textarea.selectionStart ?? value.length;
            const viewerLines = Math.max(
              1,
              Math.min(
                4,
                parseInt(
                  getComputedStyle(document.documentElement)
                    .getPropertyValue('--focus-screen-lines'),
                  10,
                ) || 1,
              ),
            );
            let contextStart = 0;
            let searchFrom = Math.max(0, caret - 1);
            for (let index = 0; index < viewerLines; index += 1) {
              const previousBreak = value.lastIndexOf('\\n', searchFrom);
              if (previousBreak < 0) {
                contextStart = 0;
                break;
              }
              contextStart = previousBreak + 1;
              searchFrom = Math.max(0, previousBreak - 1);
            }
            const nextBreak = value.indexOf('\\n', caret);
            const contextEnd = nextBreak < 0 ? value.length : nextBreak;
            const contextText = value.slice(contextStart, contextEnd);
            const contextCaret = caret - contextStart;

            const style = getComputedStyle(textarea);
            const mirror = document.createElement('div');
            // The writing pad is the single source of truth for wrapping.
            // The lower display mirrors its current visual row; zoom is paint-only.
            const contentWidth = textarea.clientWidth
              - parseFloat(style.paddingLeft)
              - parseFloat(style.paddingRight);
            Object.assign(mirror.style, {
              position: 'fixed',
              visibility: 'hidden',
              pointerEvents: 'none',
              left: '-10000px',
              top: '0',
              width: `${Math.max(1, contentWidth)}px`,
              margin: '0',
              padding: '0',
              border: '0',
              font: style.font,
              fontFamily: style.fontFamily,
              fontSize: style.fontSize,
              fontWeight: style.fontWeight,
              fontStyle: style.fontStyle,
              letterSpacing: style.letterSpacing,
              lineHeight: style.lineHeight,
              textTransform: style.textTransform,
              textIndent: style.textIndent,
              tabSize: style.tabSize,
              whiteSpace: 'pre-wrap',
              overflowWrap: style.overflowWrap,
              wordBreak: style.wordBreak,
            });

            const before = document.createTextNode(contextText.slice(0, contextCaret));
            const marker = document.createElement('span');
            marker.textContent = '\\u200b';
            const after = document.createTextNode(contextText.slice(contextCaret));
            mirror.append(before, marker, after);
            document.body.appendChild(mirror);

            const markerTop = marker.getBoundingClientRect().top;
            const characterTop = index => {
              const range = document.createRange();
              const node = index < contextCaret ? before : after;
              const offset = index < contextCaret ? index : index - contextCaret;
              range.setStart(node, offset);
              range.setEnd(node, offset + 1);
              const top = range.getBoundingClientRect().top;
              range.detach();
              return top;
            };
            const onCaretRow = index => Math.abs(characterTop(index) - markerTop) < 1;

            let visualStart = contextCaret;
            while (
              visualStart > 0
              && contextText[visualStart - 1] !== '\\n'
              && onCaretRow(visualStart - 1)
            ) {
              visualStart -= 1;
            }
            let visualEnd = contextCaret;
            while (visualEnd < contextText.length && onCaretRow(visualEnd)) visualEnd += 1;

            const rows = [contextText.slice(visualStart, visualEnd) || ' '];
            let scan = visualStart - 1;
            if (scan >= 0 && contextText[scan] === '\\n') scan -= 1;
            while (rows.length < viewerLines && scan >= 0) {
              if (contextText[scan] === '\\n') {
                rows.unshift(' ');
                scan -= 1;
                continue;
              }
              const rowTop = characterTop(scan);
              let rowStart = scan;
              while (
                rowStart > 0
                && contextText[rowStart - 1] !== '\\n'
                && Math.abs(characterTop(rowStart - 1) - rowTop) < 1
              ) {
                rowStart -= 1;
              }
              rows.unshift(contextText.slice(rowStart, scan + 1) || ' ');
              scan = rowStart - 1;
              if (scan >= 0 && contextText[scan] === '\\n') scan -= 1;
            }

            focusLine.textContent = rows.join('\\n');
            mirror.remove();
          };

          // Replace caret-row mirroring with a continuous LCD-style stream.
          // Each generated line begins exactly where the prior line ended.
          window.__writerSketchbookFocusAnchor = 0;
          window.__writerSketchbookFocusReviewing = false;
          window.__writerSketchbookBuildFocusLines = (value, capacity) => {
            const lines = [];
            let position = 0;
            while (position < value.length) {
              if (value[position] === '\\n') {
                lines.push({start: position, end: position + 1, text: ' '});
                position += 1;
                continue;
              }

              const nextBreak = value.indexOf('\\n', position);
              const paragraphEnd = nextBreak < 0 ? value.length : nextBreak;
              let lineEnd = Math.min(position + capacity, paragraphEnd);

              if (lineEnd < paragraphEnd) {
                let wordBreak = -1;
                for (let index = lineEnd; index > position; index -= 1) {
                  if (value[index - 1] === ' ' || value[index - 1] === '\\t') {
                    wordBreak = index - 1;
                    break;
                  }
                }
                if (wordBreak > position) lineEnd = wordBreak + 1;
              }

              let nextPosition = lineEnd;
              while (
                nextPosition < paragraphEnd
                && (value[nextPosition] === ' ' || value[nextPosition] === '\\t')
              ) {
                nextPosition += 1;
              }

              lines.push({
                start: position,
                end: nextPosition,
                text: value.slice(position, lineEnd) || ' ',
              });
              position = nextPosition;
              if (position === paragraphEnd && paragraphEnd < value.length) {
                position += 1;
              }
            }
            if (!lines.length || value.endsWith('\\n')) {
              lines.push({start: value.length, end: value.length, text: ' '});
            }
            return lines;
          };

          window.__writerSketchbookSyncFocusLine = (followCaret = true) => {
            const textarea = document.querySelector('.writer-pad textarea');
            const focusLine = document.querySelector('.focus-screen-line');
            if (!textarea || !focusLine) return;

            const rootStyle = getComputedStyle(document.documentElement);
            const viewerRows = Math.max(
              1,
              Math.min(
                4,
                parseInt(rootStyle.getPropertyValue('--focus-screen-lines'), 10) || 1,
              ),
            );
            const zoom = Math.max(
              1,
              parseFloat(rootStyle.getPropertyValue('--focus-screen-zoom')) || 1,
            );
            const focusStyle = getComputedStyle(focusLine);
            const measuringCanvas = document.createElement('canvas');
            const measuringContext = measuringCanvas.getContext('2d');
            measuringContext.font = focusStyle.font;
            const cellWidth = Math.max(
              1,
              measuringContext.measureText('M').width,
            );
            const physicalColumns = Math.max(
              1,
              Math.floor(
                (
                  focusLine.clientWidth
                  - parseFloat(focusStyle.paddingLeft)
                  - parseFloat(focusStyle.paddingRight)
                ) / cellWidth
              ) - 1,
            );
            const capacity = Math.max(
              1,
              Math.min(Math.floor(80 / zoom), physicalColumns),
            );
            const lines = window.__writerSketchbookBuildFocusLines(
              textarea.value,
              capacity,
            );
            window.__writerSketchbookFocusLines = lines;
            const caret = textarea.selectionStart ?? textarea.value.length;
            let caretLine = lines.findIndex(
              line => caret >= line.start && caret < line.end,
            );
            if (caretLine < 0) caretLine = lines.length - 1;

            if (followCaret || !window.__writerSketchbookFocusReviewing) {
              window.__writerSketchbookFocusAnchor = Math.max(
                0,
                caretLine - viewerRows + 1,
              );
              window.__writerSketchbookFocusReviewing = false;
            }

            const maximumAnchor = Math.max(0, lines.length - viewerRows);
            window.__writerSketchbookFocusAnchor = Math.max(
              0,
              Math.min(window.__writerSketchbookFocusAnchor, maximumAnchor),
            );
            focusLine.replaceChildren();
            const visibleLines = lines.slice(
              window.__writerSketchbookFocusAnchor,
              window.__writerSketchbookFocusAnchor + viewerRows,
            );
            visibleLines.forEach((line, rowIndex) => {
              const absoluteLineIndex =
                window.__writerSketchbookFocusAnchor + rowIndex;
              const row = document.createElement('div');
              row.className = 'focus-screen-row';
              if (absoluteLineIndex !== caretLine) {
                row.textContent = line.text;
                focusLine.appendChild(row);
                return;
              }

              const caretOffset = Math.max(
                0,
                Math.min(caret - line.start, line.text.length),
              );
              row.appendChild(
                document.createTextNode(line.text.slice(0, caretOffset)),
              );
              const caretCell = document.createElement('span');
              caretCell.className = 'focus-screen-caret';
              row.appendChild(caretCell);
              if (caretOffset < line.text.length) {
                row.appendChild(
                  document.createTextNode(line.text.slice(caretOffset)),
                );
              }
              focusLine.appendChild(row);
            });
            focusLine.dataset.capacity = String(capacity);
          };

          const syncFocusLine = event => {
            if (!event.target?.matches?.('.writer-pad textarea')) return;
            if (
              window.__writerSketchbookFocusReviewing
              && (
                event.type === 'select'
                || (
                  event.type === 'keyup'
                  && (event.key === 'ArrowUp' || event.key === 'ArrowDown')
                )
              )
            ) return;
            window.__writerSketchbookFocusReviewing = false;
            requestAnimationFrame(() =>
              window.__writerSketchbookSyncFocusLine(true)
            );
          };
          document.addEventListener('keydown', event => {
            if (!event.target?.matches?.('.writer-pad textarea')) return;
            if (event.key !== 'ArrowUp' && event.key !== 'ArrowDown') return;
            event.preventDefault();
            const textarea = event.target;
            const lines = window.__writerSketchbookFocusLines || [];
            if (!lines.length) return;
            const caret = textarea.selectionStart ?? 0;
            let currentLine = lines.findIndex(
              line => caret >= line.start && caret < line.end,
            );
            if (currentLine < 0) currentLine = lines.length - 1;
            const targetLine = Math.max(
              0,
              Math.min(
                lines.length - 1,
                currentLine + (event.key === 'ArrowDown' ? 1 : -1),
              ),
            );
            if (targetLine === currentLine) return;
            const currentColumn = Math.max(
              0,
              Math.min(
                caret - lines[currentLine].start,
                lines[currentLine].text.length,
              ),
            );
            const targetOffset = lines[targetLine].start + Math.min(
              currentColumn,
              lines[targetLine].text.length,
            );
            textarea.setSelectionRange(targetOffset, targetOffset);
            window.__writerSketchbookFocusReviewing = false;
            requestAnimationFrame(() =>
              window.__writerSketchbookSyncFocusLine(true)
            );
          }, true);
          document.addEventListener('input', syncFocusLine, true);
          document.addEventListener('keyup', syncFocusLine, true);
          document.addEventListener('click', syncFocusLine, true);
          document.addEventListener('select', syncFocusLine, true);
          document.addEventListener('pointerdown', event => {
            if (!event.target?.closest?.('.focus-screen')) return;
            event.preventDefault();
            const textarea = document.querySelector('.writer-pad textarea');
            if (!textarea) return;
            textarea.focus({preventScroll: true});
            window.__writerSketchbookFocusReviewing = false;
            requestAnimationFrame(() =>
              window.__writerSketchbookSyncFocusLine(true)
            );
          }, true);
          window.addEventListener('resize', () => {
            requestAnimationFrame(window.__writerSketchbookSyncFocusLine);
          });
          window.__writerSketchbookFocusLineInstalled = true;
        }

        if (!window.__writerSketchbookConsoleInstalled) {
          const enabledButtons = selector => [...document.querySelectorAll(selector)]
            .filter(button => !button.disabled && !button.classList.contains('disabled'));
          const commands = () => enabledButtons('.main-command');
          const projectCommands = () => enabledButtons('.project-workspace .workspace-button');
          const consolePanel = () => document.querySelector('.main-menu-panel');

          const menuIsOpen = () =>
            consolePanel()?.classList.contains('menu-open') ?? false;

          window.__writerSketchbookOpenCommandMenu = () => {
            const panel = consolePanel();
            const buttons = commands();
            if (!panel || !buttons.length || menuIsOpen()) return;

            const active = document.activeElement;
            const textarea = active?.matches?.('.writer-pad textarea')
              ? active
              : document.querySelector('.writer-pad textarea');
            window.__writerSketchbookPreviousFocus = active;
            window.__writerSketchbookEditorState = textarea
              ? {
                  element: textarea,
                  start: textarea.selectionStart,
                  end: textarea.selectionEnd,
                  direction: textarea.selectionDirection,
                  scrollTop: textarea.scrollTop,
                }
              : null;
            panel.classList.add('menu-open');
            panel.setAttribute('aria-hidden', 'false');
            requestAnimationFrame(() => commands()[0]?.focus());
          };

          window.__writerSketchbookCloseCommandMenu = (restoreFocus = true) => {
            const panel = consolePanel();
            if (!panel) return;
            panel.classList.remove('menu-open');
            panel.setAttribute('aria-hidden', 'true');
            if (!restoreFocus) return;

            const editorState = window.__writerSketchbookEditorState;
            if (editorState?.element?.isConnected) {
              const textarea = editorState.element;
              textarea.focus({preventScroll: true});
              if (editorState.start !== null && editorState.end !== null) {
                textarea.setSelectionRange(
                  editorState.start,
                  editorState.end,
                  editorState.direction || 'none',
                );
              }
              textarea.scrollTop = editorState.scrollTop;
              requestAnimationFrame(() =>
                window.__writerSketchbookSyncFocusLine?.(true)
              );
              return;
            }

            const previous = window.__writerSketchbookPreviousFocus;
            if (previous?.isConnected) previous.focus({preventScroll: true});
            else document.querySelector('.writer-pad textarea')?.focus({preventScroll: true});
          };

          document.addEventListener('keydown', event => {
            if (event.key === 'Escape') {
              if (document.activeElement?.closest?.('.q-dialog')) return;
              event.preventDefault();
              event.stopPropagation();
              if (menuIsOpen()) {
                window.__writerSketchbookCloseCommandMenu(true);
              } else if (document.activeElement?.closest?.('.project-file-viewer')) {
                const step = document.querySelector('.sequence-step.selected')
                  || document.querySelector('.sequence-step');
                step?.focus();
              } else {
                window.__writerSketchbookOpenCommandMenu();
              }
              return;
            }

            const inCommandMenu = menuIsOpen();
            if (!inCommandMenu) {
              const readingPage = document.querySelector('.draft-page, .sequence-viewer');
              const library = document.querySelector('.library-file-list, .page-library-list');
              const project = document.querySelector('.project-workspace');
              const active = document.activeElement;
              const sequenceGrid = active?.closest?.('.sequence-step-grid');
              const chunkList = active?.closest?.('.project-file-viewer');
              if (!event.altKey && !event.ctrlKey && !event.metaKey && !event.shiftKey) {
                const gridKeys = ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home', 'End'];
                if (sequenceGrid?.classList.contains('page-sequence-list')) {
                  gridKeys.push('PageUp', 'PageDown');
                }
                if (sequenceGrid && gridKeys.includes(event.key)) {
                  const steps = enabledButtons('.sequence-step-grid .sequence-step');
                  const index = steps.indexOf(active);
                  if (index >= 0) {
                    event.preventDefault();
                    const columns = getComputedStyle(sequenceGrid).gridTemplateColumns.split(' ').length;
                    const visibleRows = Math.max(1, Math.floor(sequenceGrid.clientHeight / active.offsetHeight));
                    const offset = {
                      ArrowLeft: -1, ArrowRight: 1, ArrowUp: -columns, ArrowDown: columns,
                      Home: -index, End: steps.length - 1 - index,
                      PageUp: -visibleRows, PageDown: visibleRows,
                    }[event.key];
                    steps[Math.max(0, Math.min(steps.length - 1, index + offset))]?.focus();
                    return;
                  }
                }
                if (chunkList && (event.key === 'ArrowUp' || event.key === 'ArrowDown')) {
                  const files = enabledButtons('.project-file-viewer .project-file');
                  const index = files.indexOf(active);
                  if (index >= 0) {
                    event.preventDefault();
                    const offset = event.key === 'ArrowUp' ? -1 : 1;
                    files[(index + offset + files.length) % files.length]?.focus();
                    return;
                  }
                }
              }
              if (
                readingPage && (active === document.body || readingPage.contains(active))
                && !event.altKey && !event.ctrlKey && !event.metaKey && !event.shiftKey
                && ['ArrowUp', 'ArrowDown', 'PageUp', 'PageDown', 'Home', 'End'].includes(event.key)
              ) {
                event.preventDefault();
                const text = readingPage.querySelector('.viewer-section-body') || readingPage;
                const lineHeight = parseFloat(getComputedStyle(text).lineHeight) || 24;
                const pageHeight = Math.max(lineHeight, readingPage.clientHeight - lineHeight);
                switch (event.key) {
                  case 'ArrowUp': readingPage.scrollTop -= lineHeight; break;
                  case 'ArrowDown': readingPage.scrollTop += lineHeight; break;
                  case 'PageUp': readingPage.scrollTop -= pageHeight; break;
                  case 'PageDown': readingPage.scrollTop += pageHeight; break;
                  case 'Home': readingPage.scrollTop = 0; break;
                  case 'End': readingPage.scrollTop = readingPage.scrollHeight; break;
                }
                return;
              }
              if (
                library && (active === document.body || library.contains(active))
                && !event.altKey && !event.ctrlKey && !event.metaKey
                && (event.key === 'ArrowUp' || event.key === 'ArrowDown')
              ) {
                const files = enabledButtons('.library-file-list .library-file, .page-library-list .page-library-file');
                if (!files.length) return;
                event.preventDefault();
                const current = files.indexOf(active);
                const selected = files.findIndex(file => file.classList.contains('selected'));
                const index = current >= 0 ? current : Math.max(0, selected);
                const offset = event.key === 'ArrowUp' ? -1 : 1;
                const next = files[(index + offset + files.length) % files.length];
                next.focus();
                next.click();
                return;
              }
              if (!project || event.altKey || event.ctrlKey || event.metaKey) return;
              if (active !== document.body && !project.contains(active)) return;
              if (active?.matches?.('input, textarea, [contenteditable]')) return;
            }

            const buttons = inCommandMenu ? commands() : projectCommands();
            const index = buttons.indexOf(document.activeElement);
            if (!buttons.length) return;

            if (event.key === 'ArrowLeft' || event.key === 'Backspace') {
              const back = buttons.find(button => button.classList.contains(
                inCommandMenu ? 'menu-back-command' : 'project-back-command'
              ));
              if (back || inCommandMenu) {
                event.preventDefault();
                event.stopPropagation();
                if (back) back.click();
                else window.__writerSketchbookCloseCommandMenu(true);
                return;
              }
            }

            if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
              event.preventDefault();
              const offset = event.key === 'ArrowUp' ? -1 : 1;
              const next = index < 0
                ? (offset < 0 ? buttons.length - 1 : 0)
                : (index + offset + buttons.length) % buttons.length;
              buttons[next].focus();
              return;
            }

            if (!inCommandMenu && event.key === 'Enter' && index >= 0) {
              event.preventDefault();
              if (!event.repeat) buttons[index].click();
              return;
            }

            if (event.key === 'Home' || event.key === 'End') {
              event.preventDefault();
              buttons[event.key === 'Home' ? 0 : buttons.length - 1]?.focus();
              return;
            }

            if (inCommandMenu && event.key === 'Tab') {
              event.preventDefault();
              const offset = event.shiftKey ? -1 : 1;
              const current = index >= 0 ? index : 0;
              buttons[(current + offset + buttons.length) % buttons.length].focus();
            }
          }, true);

          document.addEventListener('click', event => {
            if (!event.target?.closest?.('.main-command')) return;
            window.__writerSketchbookCloseCommandMenu(true);
          }, true);

          window.__writerSketchbookConsoleInstalled = true;
        }
        """
    )

    def refresh_all() -> None:
        render_header.refresh()
        render_main_menu.refresh()
        render_workspace.refresh()
        render_footer.refresh()

    def focus_sequence_selection(focus_chunks: bool = False) -> None:
        ui.run_javascript(
            f"""
            requestAnimationFrame(() => {{
              if (document.querySelector('.main-menu-panel.menu-open')) return;
              const step = document.querySelector('.sequence-step.selected')
                || document.querySelector('.sequence-step');
              const chunk = document.querySelector('.project-file.selected')
                || document.querySelector('.project-file');
              ({json.dumps(focus_chunks)} ? chunk || step : step)?.focus();
            }});
            """
        )

    def switch_workspace(
        workspace: Workspace,
        *,
        remember: bool = True,
        force_refresh: bool = False,
    ) -> None:
        previous_workspace = state.workspace
        if workspace is previous_workspace and not force_refresh:
            return
        if workspace is not Workspace.SEQUENCE:
            state.naming_sequence_page = False
        if state.session.capturing_title and workspace is not Workspace.WRITE:
            state.session.finish_title()
        if workspace is not previous_workspace and remember:
            if not state.workspace_history or state.workspace_history[-1] is not previous_workspace:
                state.workspace_history.append(previous_workspace)
        state.workspace = workspace
        if workspace is Workspace.LIBRARY and state.session.clips:
            clip_ids = [clip.id for clip in state.session.clips]
            if state.selected_library_clip_id not in clip_ids:
                state.selected_library_clip_id = clip_ids[0]
        refresh_all()
        if workspace in (Workspace.SEQUENCE, Workspace.PAGE_SEQUENCE):
            focus_sequence_selection()

    def return_to_previous_workspace() -> None:
        if not state.workspace_history:
            return
        switch_workspace(state.workspace_history.pop(), remember=False)

    def start_new_chunk() -> None:
        if state.project is None:
            switch_workspace(Workspace.PROJECT)
            return
        clip = state.session.create_chunk()
        state.selected_library_clip_id = clip.id
        switch_workspace(Workspace.WRITE, force_refresh=True)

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
        render_footer.refresh()

    def open_selected_library_chunk() -> None:
        clip_id = state.selected_library_clip_id
        if clip_id is None and state.session.clips:
            clip_id = state.session.clips[0].id
            state.selected_library_clip_id = clip_id
        if clip_id is None:
            state.save_status = "No chunks to open"
            render_header.refresh()
            return
        open_clip(clip_id)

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
        state.selected_page_id = state.session.active_page_id
        state.selected_page_position = None
        state.page_panel = "list"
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
        state.selected_page_id = state.session.active_page_id
        state.selected_page_position = None
        state.page_panel = "list"
        state.project_panel = "menu"
        state.save_status = f"Project: {project.name}"
        switch_workspace(Workspace.LIBRARY)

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
        state.selected_page_id = None
        state.selected_page_position = None
        state.page_panel = "list"
        state.project_panel = "menu"
        state.save_status = f"Closed: {project_name}"
        refresh_all()

    def request_delete_project() -> None:
        project = state.project
        if project is None:
            return

        dialog = ui.dialog()
        with dialog, ui.card().classes("delete-chunk-dialog"):
            ui.label("Delete project?").classes("workspace-title")
            ui.label(project.name).classes("delete-chunk-name")
            ui.label(
                "This permanently removes the project and all of its local chunks, "
                "pages, sequences, and exports. This cannot be undone."
            ).classes("delete-chunk-warning")
            with ui.row().classes("delete-chunk-actions"):
                _control_button("Cancel", dialog.close)

                def confirm_delete() -> None:
                    state.repository.close()
                    try:
                        deleted = project_catalog.delete(project)
                    except OSError:
                        deleted = False
                    if not deleted:
                        state.repository = SQLiteRepository(
                            project_catalog.database_path(project)
                        )
                        state.session = WritingSession(state.repository)
                        state.save_status = f"Could not delete project: {project.name}"
                        dialog.close()
                        refresh_all()
                        return

                    state.repository = SQLiteRepository(":memory:")
                    state.session = WritingSession(state.repository)
                    state.project = None
                    state.selected_library_clip_id = None
                    state.selected_placement_id = None
                    state.selected_sequence_position = None
                    state.selected_page_id = None
                    state.selected_page_position = None
                    state.page_panel = "list"
                    state.project_panel = "menu"
                    state.save_status = f"Deleted project: {project.name}"
                    dialog.close()
                    refresh_all()

                _control_button("Delete Project", confirm_delete)
        dialog.open()

    def export_project() -> None:
        export_sequence()

    def copy_appearance(source: AppearancePreferences) -> None:
        for field_name in AppearancePreferences.__dataclass_fields__:
            setattr(appearance, field_name, getattr(source, field_name))

    def save_appearance() -> None:
        state.active_theme_name = "Custom"
        preference_store.save(appearance)
        apply_appearance()

    def apply_saved_theme(name: str) -> None:
        if name == "Custom":
            state.active_theme_name = "Custom"
            render_workspace.refresh()
            return
        saved_theme = theme_store.load_all().get(name)
        if saved_theme is None:
            state.save_status = f"Theme not found: {name}"
            render_header.refresh()
            return
        copy_appearance(saved_theme)
        state.active_theme_name = name
        preference_store.save(appearance)
        apply_appearance()
        state.save_status = f"Theme: {name}"
        render_header.refresh()
        render_workspace.refresh()

    def save_current_theme(name: str) -> None:
        try:
            saved_name = theme_store.save_theme(name, appearance)
        except ValueError as error:
            state.save_status = str(error)
            render_header.refresh()
            return
        state.active_theme_name = saved_name
        state.save_status = f"Saved theme: {saved_name}"
        render_header.refresh()
        render_workspace.refresh()

    def set_background(color: str) -> None:
        if HEX_COLOR.fullmatch(color or ""):
            appearance.background_color = color
            save_appearance()

    def set_toolbar_color(color: str) -> None:
        if HEX_COLOR.fullmatch(color or ""):
            appearance.toolbar_color = color
            save_appearance()

    def set_toolbar_intensity(intensity: int) -> None:
        appearance.toolbar_intensity = max(0, min(100, intensity))
        save_appearance()
        render_workspace.refresh()

    def set_interface_font_family(font_family: str) -> None:
        if font_family in FONT_FAMILIES:
            appearance.interface_font_family = font_family
            save_appearance()

    def set_interface_font_size(font_size: int) -> None:
        appearance.interface_font_size = max(12, min(22, font_size))
        save_appearance()
        render_workspace.refresh()

    def set_backlight(color: str) -> None:
        if HEX_COLOR.fullmatch(color or ""):
            appearance.backlight_color = color
            save_appearance()

    def set_intensity(intensity: int) -> None:
        appearance.backlight_intensity = max(0, min(100, intensity))
        save_appearance()
        render_workspace.refresh()

    def set_font_family(font_family: str) -> None:
        if font_family in FONT_FAMILIES:
            appearance.font_family = font_family
            save_appearance()

    def set_font_size(font_size: int) -> None:
        appearance.font_size = max(14, min(32, font_size))
        save_appearance()
        render_workspace.refresh()

    def set_focus_screen_zoom(zoom: float) -> None:
        appearance.focus_screen_zoom = max(1.0, min(2.5, round(zoom, 1)))
        save_appearance()
        render_workspace.refresh()

    def set_focus_screen_lines(lines: int) -> None:
        appearance.focus_screen_lines = max(1, min(4, lines))
        save_appearance()
        render_workspace.refresh()

    def set_focus_screen_panel_intensity(intensity: int) -> None:
        appearance.focus_screen_panel_intensity = max(0, min(100, intensity))
        save_appearance()
        render_workspace.refresh()

    def restore_appearance_defaults() -> None:
        defaults = AppearancePreferences()
        appearance.background_color = defaults.background_color
        appearance.backlight_color = defaults.backlight_color
        appearance.backlight_intensity = defaults.backlight_intensity
        appearance.font_family = defaults.font_family
        appearance.font_size = defaults.font_size
        appearance.toolbar_color = defaults.toolbar_color
        appearance.toolbar_intensity = defaults.toolbar_intensity
        appearance.interface_font_family = defaults.interface_font_family
        appearance.interface_font_size = defaults.interface_font_size
        appearance.focus_screen_zoom = defaults.focus_screen_zoom
        appearance.focus_screen_lines = defaults.focus_screen_lines
        appearance.focus_screen_panel_intensity = (
            defaults.focus_screen_panel_intensity
        )
        save_appearance()
        render_workspace.refresh()

    def open_clip(clip_id: str) -> None:
        state.session.open_clip(clip_id)
        switch_workspace(Workspace.WRITE, force_refresh=True)

    def open_saved_page(page_id: str) -> None:
        if not state.session.open_page(page_id):
            return
        state.selected_page_id = page_id
        state.selected_sequence_position = None
        state.selected_placement_id = None
        state.page_panel = "list"
        state.naming_sequence_page = False
        switch_workspace(Workspace.SEQUENCE, force_refresh=True)

    def save_sequence_page() -> None:
        page = state.session.active_page
        if page is None or not state.session.save_active_page():
            return
        state.save_status = f"Saved page: {page.title}"
        render_header.refresh()
        focus_sequence_selection()

    def begin_sequence_page_name() -> None:
        if state.session.active_page is None:
            return
        state.naming_sequence_page = True
        render_workspace.refresh()
        render_footer.refresh()

    def cancel_sequence_page_name() -> None:
        state.naming_sequence_page = False
        render_workspace.refresh()
        render_footer.refresh()
        focus_sequence_selection()

    def finish_sequence_page_name(name: str) -> None:
        page = state.session.active_page
        if page is None:
            return
        state.session.rename_page(page.id, name)
        state.save_status = f"Saved page: {page.title}"
        render_header.refresh()
        cancel_sequence_page_name()

    def open_selected_saved_page() -> None:
        if state.selected_page_id is not None:
            open_saved_page(state.selected_page_id)

    def begin_page_name(mode: str) -> None:
        state.page_panel = mode
        render_workspace.refresh()
        render_footer.refresh()

    def cancel_page_name() -> None:
        begin_page_name("list")

    def finish_page_name(name: str) -> None:
        if state.page_panel == "new":
            page = state.session.create_page(name)
            state.save_status = f"Page: {page.title}"
            open_saved_page(page.id)
        elif state.page_panel == "rename" and state.selected_page_id is not None:
            state.session.rename_page(state.selected_page_id, name)
            cancel_page_name()

    def request_delete_page() -> None:
        page = state.session.page_by_id(state.selected_page_id)
        if page is None:
            return
        dialog = ui.dialog()
        with dialog, ui.card().classes("delete-chunk-dialog"):
            ui.label("Delete page?").classes("workspace-title")
            ui.label(page.title).classes("delete-chunk-name")
            ui.label(
                "This permanently removes the page and its references from Page Sequence. "
                "All source chunks remain in Library."
            ).classes("delete-chunk-warning")
            with ui.row().classes("delete-chunk-actions"):
                _control_button("Cancel", dialog.close)

                def confirm_delete() -> None:
                    was_active = state.session.active_page_id == page.id
                    if state.session.delete_page(page.id):
                        state.selected_page_id = state.session.active_page_id
                        if was_active:
                            state.selected_sequence_position = None
                            state.selected_placement_id = None
                        state.save_status = f"Deleted page: {page.title}"
                        dialog.close()
                        refresh_all()
                    else:
                        dialog.close()

                _control_button("Delete Page", confirm_delete)
        dialog.open()

    def select_page_position(position: int, focus_pages: bool) -> None:
        state.selected_page_position = position
        render_workspace.refresh()
        focus_sequence_selection(focus_pages)

    def assign_page_position(page_id: str) -> None:
        position = state.selected_page_position
        if position is None:
            state.save_status = "Select a page position first"
        else:
            state.session.assign_page(position, page_id)
            state.selected_page_id = page_id
            state.save_status = f"Page position {position + 1:03d} assigned"
        render_header.refresh()
        render_workspace.refresh()
        focus_sequence_selection()

    def clear_selected_page_position() -> None:
        position = state.selected_page_position
        if position is None or position not in state.session.manuscript:
            return
        state.session.clear_page_position(position)
        state.save_status = f"Page position {position + 1:03d} cleared"
        render_header.refresh()
        render_workspace.refresh()
        focus_sequence_selection()

    def open_selected_page_position() -> None:
        page_id = state.session.manuscript.get(state.selected_page_position)
        if page_id is not None:
            open_saved_page(page_id)

    def select_sequence_position(position: int, focus_chunks: bool) -> None:
        state.selected_sequence_position = position
        placement = state.session.placement_at(position)
        state.selected_placement_id = placement.id if placement is not None else None
        render_workspace.refresh()
        focus_sequence_selection(focus_chunks)

    def open_selected_placement() -> None:
        placement = (
            state.session.placement_at(state.selected_sequence_position)
            if state.selected_sequence_position is not None
            else None
        )
        if placement is not None:
            open_clip(placement.clip_id)

    def remove_sequence_position(position: int) -> None:
        placement = state.session.placement_at(position)
        if placement is None:
            return
        state.selected_sequence_position = position
        state.session.remove_placement(placement.id)
        state.selected_placement_id = None
        state.save_status = f"Cleared sequence position {position + 1:02d}"
        render_header.refresh()
        render_main_menu.refresh()
        render_workspace.refresh()
        focus_sequence_selection()

    def remove_selected_placement() -> None:
        if state.selected_sequence_position is not None:
            remove_sequence_position(state.selected_sequence_position)

    def request_clear_sequence() -> None:
        page = state.session.active_page
        if page is None or not state.session.placements:
            return

        dialog = ui.dialog()
        with dialog, ui.card().classes("delete-chunk-dialog"):
            ui.label("Clear sequence?").classes("workspace-title")
            ui.label(page.title).classes("delete-chunk-name")
            ui.label(
                "This removes all chunk placements from this page's 12-step "
                "sequence. Every source chunk remains in Library."
            ).classes("delete-chunk-warning")
            with ui.row().classes("delete-chunk-actions"):
                _control_button("Cancel", dialog.close)

                def confirm_clear() -> None:
                    if state.session.clear_sequence():
                        state.selected_placement_id = None
                        state.save_status = f"Cleared sequence: {page.title}"
                    dialog.close()
                    refresh_all()
                    focus_sequence_selection()

                _control_button("Clear Sequence", confirm_clear)
        dialog.open()

    def request_delete_library_clip(clip_id: str) -> None:
        clip = state.session.clip_by_id(clip_id)
        if clip is None:
            return

        dialog = ui.dialog()
        with dialog, ui.card().classes("delete-chunk-dialog"):
            ui.label("Delete chunk?").classes("workspace-title")
            ui.label(clip.title).classes("delete-chunk-name")
            ui.label(
                "This permanently removes the local chunk and clears it from "
                "every sequence position."
            ).classes("delete-chunk-warning")
            with ui.row().classes("delete-chunk-actions"):
                _control_button("Cancel", dialog.close)

                def confirm_delete() -> None:
                    if not state.session.delete_clip(clip_id):
                        dialog.close()
                        return
                    state.selected_library_clip_id = (
                        state.session.clips[0].id if state.session.clips else None
                    )
                    if state.selected_placement_id is not None and not any(
                        placement.id == state.selected_placement_id
                        for placement in state.session.placements
                    ):
                        state.selected_placement_id = None
                    state.save_status = f"Deleted: {clip.title}"
                    dialog.close()
                    refresh_all()

                _control_button("Delete", confirm_delete)
        dialog.open()

    def request_delete_selected_library_chunk() -> None:
        if state.selected_library_clip_id is not None:
            request_delete_library_clip(state.selected_library_clip_id)

    def assign_sequence_clip(clip_id: str) -> None:
        state.selected_library_clip_id = clip_id
        if state.selected_sequence_position is None:
            state.save_status = "Select a sequence position first"
            render_header.refresh()
            render_workspace.refresh()
            focus_sequence_selection()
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
        focus_sequence_selection()

    @ui.refreshable
    def render_header() -> None:
        with ui.row().classes("app-header"):
            ui.label("Writer's Sketchbook").classes("workspace-title")
            ui.label(state.save_status).classes("save-status")

    @ui.refreshable
    def render_main_menu() -> None:
        with ui.element("nav").props(
            'aria-label="Writer command menu" aria-hidden="true"'
        ).classes("main-menu-panel"):
            with ui.column().classes("main-menu-surface"):
                with ui.row().classes("main-menu-heading"):
                    ui.label("Writer's Sketchbook").classes("main-menu-title")
                    ui.label("Esc closes").classes("main-menu-hint")

                with ui.column().classes("main-menu-section"):
                    ui.label("Go to").classes("main-menu-section-title")
                    for workspace in WORKSPACE_SHORTCUTS.values():
                        label = workspace.value
                        if workspace is state.workspace:
                            label = f"{label} · current"
                        _control_button(
                            label,
                            lambda selected=workspace: switch_workspace(selected),
                            command=True,
                        )

                with ui.column().classes("main-menu-section main-menu-return"):
                    ui.label("Return").classes("main-menu-section-title")
                    back = ui.button(
                        "Back to previous screen",
                        on_click=return_to_previous_workspace,
                    ).props("flat no-caps").classes(
                        "workspace-button main-command menu-back-command"
                    )
                    if not state.workspace_history:
                        back.props("disable")
                    ui.button("Continue writing").props("flat no-caps").classes(
                        "workspace-button main-command menu-continue-command"
                    )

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
                request_delete_project,
                export_project,
                show_project_menu,
            )
            if state.project_panel != "new":
                ui.run_javascript(
                    """
                    requestAnimationFrame(() => {
                      if (document.querySelector('.main-menu-panel.menu-open')) return;
                      document.querySelector(
                        '.project-workspace .workspace-button:not([disabled]):not(.disabled)'
                      )?.focus();
                    });
                    """
                )
        elif state.workspace is Workspace.WRITE:
            _write_workspace(
                state,
                begin_rename,
                finish_title,
            )
        elif state.workspace is Workspace.SEQUENCE:
            _sequence_workspace(
                state,
                select_sequence_position,
                open_selected_placement,
                remove_selected_placement,
                remove_sequence_position,
                request_clear_sequence,
                assign_sequence_clip,
                finish_sequence_page_name,
                cancel_sequence_page_name,
            )
        elif state.workspace is Workspace.PAGES:
            _pages_workspace(state, open_saved_page, finish_page_name, cancel_page_name)
        elif state.workspace is Workspace.PAGE_SEQUENCE:
            _page_sequence_workspace(
                state,
                select_page_position,
                open_selected_page_position,
                clear_selected_page_position,
                assign_page_position,
            )
        elif state.workspace is Workspace.LIBRARY:
            _library_workspace(state, open_clip)
        elif state.workspace is Workspace.FINAL:
            _final_workspace(state, export_sequence)
        elif state.workspace is Workspace.DRAFT:
            _draft_workspace(state, export_sequence)
        else:
            _preferences_workspace(
                appearance,
                sorted(theme_store.load_all(), key=str.casefold),
                state.active_theme_name,
                apply_saved_theme,
                save_current_theme,
                set_toolbar_color,
                set_toolbar_intensity,
                set_interface_font_family,
                set_interface_font_size,
                set_background,
                set_backlight,
                set_intensity,
                set_font_family,
                set_font_size,
                set_focus_screen_zoom,
                set_focus_screen_lines,
                set_focus_screen_panel_intensity,
                restore_appearance_defaults,
            )
        if state.workspace in (Workspace.FINAL, Workspace.DRAFT):
            ui.run_javascript(
                """
                requestAnimationFrame(() => {
                  if (document.querySelector('.main-menu-panel.menu-open')) return;
                  document.querySelector('.draft-page, .sequence-viewer')?.focus({preventScroll: true});
                });
                """
            )

    @ui.refreshable
    def render_footer() -> None:
        with ui.row().classes("app-footer"):
            ui.label(f"Mode: {state.workspace.value}").classes("footer-mode")
            if state.workspace is Workspace.WRITE:
                with ui.row().classes("footer-actions"):
                    if state.session.active_clip is None:
                        _control_button(
                            "New Chunk",
                            start_new_chunk,
                            disabled=state.project is None,
                        )
                        _control_button(
                            "Open from Library",
                            lambda: switch_workspace(Workspace.LIBRARY),
                            disabled=state.project is None,
                        )
                    elif state.session.capturing_title:
                        _control_button("Finish Title", finish_title)
                        _control_button("Close", close_active_chunk)
                    else:
                        _control_button("New Chunk", start_new_chunk)
                        _control_button("Save", save_active_chunk)
                        _control_button("Rename", begin_rename)
                        _control_button("Close", close_active_chunk)
            elif state.workspace is Workspace.LIBRARY:
                with ui.row().classes("footer-actions"):
                    _control_button(
                        "New Chunk", start_new_chunk, disabled=state.project is None
                    )
                    _control_button(
                        "Open",
                        open_selected_library_chunk,
                        disabled=state.selected_library_clip_id is None,
                    )
                    _control_button(
                        "Delete",
                        request_delete_selected_library_chunk,
                        disabled=state.selected_library_clip_id is None,
                    )
            elif state.workspace is Workspace.PAGES and state.page_panel == "list":
                with ui.row().classes("footer-actions"):
                    _control_button(
                        "New Page", lambda: begin_page_name("new"), disabled=state.project is None
                    )
                    _control_button(
                        "Open Page", open_selected_saved_page, disabled=state.selected_page_id is None
                    )
                    _control_button(
                        "Rename", lambda: begin_page_name("rename"), disabled=state.selected_page_id is None
                    )
                    _control_button(
                        "Delete Page", request_delete_page, disabled=state.selected_page_id is None
                    )
            elif state.workspace is Workspace.SEQUENCE and not state.naming_sequence_page:
                with ui.row().classes("footer-actions"):
                    _control_button("Save Page", save_sequence_page, disabled=state.project is None or state.session.active_page is None)
                    _control_button("Name Page", begin_sequence_page_name, disabled=state.project is None or state.session.active_page is None)
            else:
                ui.element("div").classes("footer-actions footer-actions-empty")
            ui.label(
                "Tab/arrows positions · Enter choose/assign · Esc back/menu"
                if state.workspace in (Workspace.SEQUENCE, Workspace.PAGE_SEQUENCE)
                else "Esc menu · arrows move · Enter choose · Left goes back"
            ).classes("footer-shortcuts")

    with ui.column().classes("app-shell"):
        render_header()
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
