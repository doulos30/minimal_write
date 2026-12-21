# Writer's Sketchbook — Development Handoff

**Checkpoint:** December 21, 2026

**Reference commit:** `66f1ca5` (`added pages`), on `main`

**Next milestone:** validate and freeze the Python prototype, then prove the distinctive writing and keyboard behavior in a minimal native Kotlin APK before porting the remaining screens.

## Where we stopped

The Python/NiceGUI prototype is now a working keyboard-first writer's deck with
the full core composition workflow. The user has been developing and testing
the experience with an external keyboard and is beginning to evaluate mobile
layouts. The Samsung Galaxy Tab S7 FE in landscape with a Bluetooth keyboard
is the main reference device. The goal is an installable, device-local app
that can operate without the development computer.

The latest completed work added named pages, their 12-position chunk sequences,
the 100-position Page Sequence, and full manuscript compilation. Save Page and
Name Page are in the Sequence footer. Pages supports creating, opening,
renaming, and deleting pages with confirmation.

The agreed interface is fixed for this stage of development:

| Workspace | Responsibility |
| --- | --- |
| Project | Create, open, save, and close local projects |
| Write | Edit individual source chunks |
| Library | Browse, preview, open, create, and delete source chunks |
| Pages | Create, name, select, and delete saved pages |
| Sequence | Edit the selected page's 12 chunk positions |
| Page Sequence | Arrange saved pages in numbered positions 001–100 |
| Sequence View | Review the assembled pages and chunk boundaries |
| Draft View | Read the continuous compiled manuscript |
| Export | Download the compiled manuscript as UTF-8 TXT |
| Preferences | Customize typography, colors, focus display, and saved themes |

Export is an action in the existing project and reading screens. The Escape
menu changes workspaces and returns to previous screens. Contextual actions
belong in the screen itself or its footer.

## Composition and persistence contract

```text
Project
  Chunk Library: independent source text
  Pages: named arrangements of up to 12 chunk references each
  Page Sequence: 100 numbered page-reference positions
  Draft View / TXT Export: derived manuscript
```

- A project supports up to 1,200 chunk placements in a manuscript, with no
  application-imposed word-count limit per chunk.
- Source chunks and pages have stable string IDs. A placement refers to an
  existing source object; the same chunk or page can occur multiple times.
- Chunk positions within each page are stored as zero-based integers 0–11. Page Sequence
  positions are stored as 0–99. The interface displays one-based positions.
- Replacing or clearing a placement changes only that reference. Deleting a
  page clears every reference to it in Page Sequence and keeps its source
  chunks. Deleting a chunk clears its placements across every page.
- Compilation iterates assigned page positions in order, then chunk positions
  in each page. It preserves repeated references, skips empty positions and
  whitespace-only chunks, and joins nonempty trimmed bodies with two newlines.
  Sequence View adds structural headings for review; TXT export contains the
  plain compiled text from Draft View.
- New projects begin with Page 1 assigned at manuscript position 001. A new
  page created afterward is an independent saved page until assigned to a
  manuscript position. Deleting the last page is supported.
- Existing prototype projects migrate their old single sequence to Page 1,
  preserving source IDs, placement IDs, ordering, gaps, and compiled text. The
  legacy table is retained; subsequent edits use the new page tables.

The current data folder is excluded from Git. Each project has a folder under
`data/projects/` containing `project.json` (ID, name, folder) and `project.db`.
Preferences and named themes use `data/preferences.json` and `data/themes.json`.
SQLite uses foreign keys and WAL journaling. The main database tables are:

| Table | Contents |
| --- | --- |
| `clips` | `id`, `title`, `body`, `created_order` |
| `pages` | `id`, `title`, `created_order` |
| `page_placements` | `page_id`, `position`, `id`, `clip_id`; unique position per page |
| `manuscript_pages` | `position`, `page_id`; unique manuscript position |
| `sequence_placements` | Legacy table retained only in migrated projects |

## Code map

| File | Use during migration |
| --- | --- |
| [writer_sketchbook/domain.py](writer_sketchbook/domain.py) | Source chunk (`Clip`), page, and placement types. Older `Chunk`/`ContentReference` experiments are not the active composition model. |
| [writer_sketchbook/session.py](writer_sketchbook/session.py) | Framework-independent writing, page/slot operations, deletion rules, and deterministic compiler. Primary reference for Kotlin domain behavior. |
| [writer_sketchbook/repository.py](writer_sketchbook/repository.py) | SQLite schema, foreign-key cascades, legacy migration, and persistence operations. |
| [writer_sketchbook/projects.py](writer_sketchbook/projects.py) | Project catalog, folder naming, and manifest. |
| [writer_sketchbook/preferences.py](writer_sketchbook/preferences.py) | Appearance settings, validation, and named themes. |
| [writer_sketchbook/app.py](writer_sketchbook/app.py) | NiceGUI screens, workspace state, keyboard handlers, focus display, and TXT download. Reference for interaction behavior. |
| [writer_sketchbook/static/app.css](writer_sketchbook/static/app.css) | Original interface styling and responsive layout. |
| [tests/test_repository.py](tests/test_repository.py) | Persistence, migration, deletion, ordering, and compilation regression cases to reproduce in Kotlin. |

## Verified at this checkpoint

- 24/24 unit tests pass. Python syntax compilation and Git whitespace checks
  pass.
- Temporary headless Chrome tests verified project navigation, Library chunk
  selection and opening, keyboard-driven chunk assignment, Escape focus
  restoration, reading scroll, page creation/rename/save, 100-position page
  assignment, clearing references through confirmed page deletion, and actual
  TXT export of multiple pages in manuscript order.
- The browser probes were temporary development checks. The 24 unit tests are
  the repeatable automated tests currently committed in the repository.
- Existing projects and preferences have persisted successfully between
  prototype restarts. The original sequence-to-page migration is covered by an
  automated test using an isolated legacy database.
- Actual Samsung hardware, Bluetooth keyboard behavior, rotation, and the
  complete mobile layout still need acceptance testing. A native Android
  package has not been created yet.

Run the prototype and checks from the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe main.py
```

Open `http://localhost:8081` on the development computer or use the computer's
LAN address and port `8081` on the tablet. The development server has reload
disabled; restart it after code changes.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q writer_sketchbook main.py
git diff --check
```

## Start here tomorrow

### 1. Validate the actual device before freezing the UI

- [ ] Keep the current committed prototype as a reference. Back up `data/`
      with the server stopped before any real-project database migration.
- [ ] Test landscape and portrait on the Samsung tablet or mobile viewer.
      Check the writing and focus-display space, footer, Escape menu, Pages,
      and the long Page Sequence list. Verify behavior with large fonts.
- [ ] With a Bluetooth keyboard, open a project, create and name a chunk,
      type and edit, open the Library, and open another chunk with Enter.
- [ ] Create two pages, assign chunks with the existing sequence workflow,
      save/name the pages, then assign them to separated positions in Page
      Sequence. Verify arrow navigation, Tab, Enter, Escape cancellation, and
      explicit clearing of positions.
- [ ] Review both compiled views using arrows and Page Up/Down, confirm the
      exported TXT order, and reopen the project after restarting the server.
- [ ] Test switching chunks or screens immediately after typing, including
      rotation and interrupted naming. Fix any reproducible data-loss or
      keyboard-focus blockers before treating the prototype as frozen.

### 2. Prototype the native interaction first

Keyboard focus, caret restoration, and virtual LCD behavior are the main
technical unknowns. The existing working UI and regression tests give the
other screens and the compiler a clear reference. Preserve the Python
implementation in this repository permanently and build the native Android
application in its own directory. The Kotlin app should reproduce the
established behavior and interaction model.

The first native milestone is a small, installable APK that can run on the
Samsung tablet using a temporary in-memory writing buffer. It should prove
the following before the rest of the application is built:

- [ ] Scaffold the Kotlin Android application and build and install a debug APK.
- [ ] Implement a genuine native multiline text editor with ordinary typing,
      selection, copy/paste, undo/redo, and caret movement.
- [ ] Use the system-paired Bluetooth keyboard as a normal physical keyboard.
      App-managed Bluetooth pairing, communication, and a custom keyboard
      driver are outside the implementation scope.
- [ ] Use one text buffer and selection/caret state for the editor and virtual
      LCD projection. Match character mapping, line wrapping, number of
      visible rows, and navigation between LCD rows.
- [ ] Implement the Escape master menu and test context-sensitive Tab,
      arrows, Enter, and Escape. Return to the same text, cursor, selection,
      and scroll position when the menu closes.
- [ ] Verify which key combinations the actual Samsung tablet delivers to
      the app. Check Bluetooth reconnect behavior, key repeat, and the
      on-screen keyboard while the physical keyboard is connected.
- [ ] Test landscape and portrait, including rotation during writing and
      menu use. Confirm the experience remains close to the Python reference.

Use native Android text input for ordinary editing and evaluate Compose's
key-event and focus APIs for application-specific navigation. Keep the writing
buffer authoritative and avoid implementing a separate text-editing engine
for the LCD projection. Once this interaction prototype is usable on the real
tablet, it becomes the foundation for the remaining port.

### 3. Establish a portable project migration path

- [ ] Decide and document a versioned transfer format before importing real
      writing into Kotlin. A project ZIP containing a manifest, the source
      text and IDs, page placements, page-sequence positions, and optional
      appearance settings is the preferred portable approach to evaluate.
- [ ] Implement export/import of the full project, or a validated SQLite
      migration tool, while preserving stable IDs, gaps, repeated references,
      and title/body text. Import into a new project by default.
- [ ] Add a round-trip regression fixture and compare the original and imported
      compiled TXT byte-for-byte (UTF-8). Include a migrated single-page
      project and a multi-page project with repeated references.
- [ ] Record the schema/format version and the migration procedure. Avoid
      relying on a live SQLite database file copied without its WAL or a
      consistent backup.

### 4. Freeze the prototype and port the remaining functionality

- [ ] Record the final reference commit and confirmed keyboard map. Keep
      optional features in [FEATURES.md](FEATURES.md) for later.
- [ ] Select the native Android UI and persistence architecture. Kotlin is the
      intended language. An Android UI toolkit and local SQLite layer (such
      as Compose and Room) are options to evaluate before implementation.
- [ ] Establish shared domain, persistence, application-state, and navigation
      interfaces, then port the domain model/compiler and persistence using
      the current Python tests as behavior specifications. Preserve the two fixed slot
      limits, IDs, ordering, and reference/deletion rules.
- [ ] Port the screen flows and focus handling against this prototype's
      working layout. Keep plain-text editing, autosave, deletion confirmation,
      the Escape menu, the context footer, and the existing focus display.
- [ ] Provide device-local data storage, session restoration, reliable save
      failure handling, and project migration/backup. Session restoration
      across a full app restart is currently planned, not implemented.
- [ ] Produce an installable Android build and run the full workflow on the
      Samsung tablet with the development computer and internet disconnected.

## Proposed parallel development plan

Once the first APK proves the writing interaction and the shared interfaces
are agreed, use coding agents in parallel where their work can be kept separate:

| Role | Responsibility |
| --- | --- |
| Backend | Kotlin domain model, compiler, SQLite/Room persistence, migration, and ported regression tests |
| Interface | Application shell, remaining workspaces, themes, and responsive layouts |
| Input | Native editor, Escape menu behavior, keyboard routing, focus restoration, and virtual LCD |
| QA / integration | Behavioral parity, device and automated testing, shared interfaces, and integration checks |

The input prototype is the initial priority. One owner should coordinate the
shared state and focus interfaces so multiple agents do not implement competing
navigation or editing systems. QA should test throughout the port against the
Python reference rather than waiting for a completed APK.

### Planning estimates

These are working estimates of active development time including testing and
supervision. They are targets, not confirmed completion dates.

| Development task | Estimated time |
| --- | --- |
| Android project and Gradle setup | 1–2 hours |
| Kotlin domain model and compiler | 1–2 hours |
| Room database and persistence | 2–3 hours |
| Application shell and Escape menu | 2–3 hours |
| Write workspace and virtual LCD | 3–5 hours |
| Library, Pages, and sequencing | 3–5 hours |
| Reading views and TXT export | 1–2 hours |
| Preferences and themes | 2–3 hours |
| Project import/export | 2–3 hours |
| Hardware testing and debugging | 4–8 hours |
| **Total** | **21–36 hours** |

The first installable APK is a Day 1 target; functional writing and composition
are a Day 2–3 target. Full parity is more realistically around Day 4–5, with a
reliable personal-use build within a week if device testing and migration go
smoothly. The actual keyboard/LCD prototype results will determine how much
time is needed. Confirm the Android development environment and the ability to
install and debug on the Samsung tablet early.

## Scope for the next session

The core interaction and composition model are established. The next work is
tablet validation, the native writing/keyboard proof, reliable data transfer,
and native packaging. Optional ideas
such as extra composition levels, search, timers, and richer exports can wait
until the standalone application is usable. Refer to [README.md](README.md)
for the implemented feature list and [FEATURES.md](FEATURES.md) for the roadmap.
