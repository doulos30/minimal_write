# Writer's Sketchbook — Roadmap

The core prototype has established writing, Library, named Pages, the 12-step
Sequence for each page, the 100-position Page Sequence, compiled reading
views, appearance settings, and keyboard-first controls.
See [README.md](README.md) for the current capabilities. This document tracks
proposed additions and milestones, with standalone operation as the immediate
priority.

## 1. Next milestone — tablet validation and Kotlin handoff

The device experience is ready for the next stage of development. The primary
target is an Android tablet or phone with an external keyboard. Writers should
be able to install the application, launch it directly, and work independently
of a development computer or internet connection.

### Platform direction

The existing Python/NiceGUI application is a working reference. Its SQLite and
Python backend currently runs on a host computer. A standalone release must
provide the application and its storage on the writer's device.

The next planned target is a native Android app written in Kotlin. Use the
working prototype as the reference for the screens, keyboard behavior, SQLite
data model, appearance settings, and deterministic compilation. The original
[design brief](writer_sketchbook.md) also describes a PWA option for later
cross-platform consideration.

### Release checklist

- [x] Complete the nested composition model: chunks, twelve chunk slots per
      page, and 100 page-reference positions feeding the compiled manuscript.
- [x] Migrate existing sequences into the first page and test the migration.
- [ ] Test the Bluetooth keyboard workflow and mobile layouts on the Samsung
      tablet, then freeze the core feature set for the Kotlin handoff.
- [ ] Create the installable Android application.
- [ ] Preserve the current screen layout, project/chunk/page/sequence model,
      themes, focus display, and Escape-menu ergonomics.
- [ ] Bundle the resources needed for core operation on the device.
- [ ] Provide local autosave and a safe migration/import path for the existing
      SQLite projects.
- [ ] Open the app directly from the device home screen, with standalone or
      fullscreen presentation where supported.
- [ ] Validate typing, editing, menu navigation, chunk assignment, reading,
      touch, and rotation on an Android tablet with an external keyboard.
- [ ] Verify the complete create, write, arrange, read, export, close, and
      reopen workflow with internet and the development computer disconnected.
- [ ] Verify that updates preserve existing projects and appearance settings.

Release goal: an installable app that provides the core workflow independently
of a running remote or desktop host.

## 2. Reliability and everyday usability

These are important foundations for everyday writing and should be developed
alongside standalone operation.

- [ ] Restore the last project, workspace, active chunk, cursor, selection,
      and reading position after closing or restarting the app.
- [ ] Preserve editing and reading state across workspace changes and rotation.
- [ ] Verify pending autosaves are flushed before switching chunks, changing
      projects, or closing the app, and display storage errors with a recovery
      option.
- [ ] Project backup and restore in a portable archive, including source
      text, stable IDs, metadata, sequence order, and optional appearance data.
- [ ] Import plain text and Markdown into chunks, and add Markdown manuscript
      export alongside the existing TXT export.
- [ ] Test archive and migration round trips, including untitled and repeated
      chunks, empty positions, and interrupted writes.
- [ ] Add a discoverable keyboard reference and configurable shortcuts that
      respect operating-system and editing shortcuts.
- [ ] Add repeatable browser or platform-level tests for the keyboard
      workflows, plus real-device accessibility and responsive-layout checks.

## 3. Optional writing and organization enhancements

These ideas can be added incrementally after the application foundation is
stable. Each should preserve the quiet, keyboard-first writing experience.

### Writing tools

- [ ] Optional live word and character count, reading time, and writing goals.
- [ ] A simple writing-session timer or sprint mode, hidden when unused.
- [ ] Optional focus presentation modes, such as a compact viewer or a
      full-height writing surface, with customizable typography and line spacing.
- [ ] System dictation testing and optional shortcuts for supported device input.

### Organizing a project

- [ ] Search chunk titles and text with a keyboard-accessible search panel.
- [ ] Recently edited chunks and a quick switcher.
- [ ] Independent chunk duplication and optional tags or folders.
- [ ] Reorder or move placements directly with keyboard shortcuts.
- [ ] Optional composition beyond the existing pages and 100-position page
      sequence, if longer projects demonstrate a need for it.
- [ ] Optional configurable boundaries between assembled chunks.

### Personalization and reading

- [ ] Additional bundled font choices and adjustable line spacing, margins,
      and line width.
- [ ] Theme import/export, including accessible high-contrast presets.
- [ ] Optional reading bookmarks or quick jump to a source chunk from a
      compiled view.
- [ ] Optional local journal lock, with a separate reviewed storage protection
      design if data-at-rest encryption is required.

### Later export options

- [ ] DOCX, PDF, or EPUB export if there is enough demand.
- [ ] Optional user-controlled integration with device file sharing and backup
      services.

## Product direction

- Keep the core app free of mandatory accounts, subscriptions, advertisements,
  and internet requirements.
- Keep source writing independent of arrangement and derived manuscripts.
- Keep keyboard navigation predictable across workspaces, with touch and mouse
  available as additional input methods.
- Prioritize local data integrity and uncomplicated reading and writing.

The first standalone release will concentrate on the existing, useful core
workflow. Optional enhancements can follow as the app is used on actual
devices.
