# Writer's Sketchbook

Writer's Sketchbook is a minimalist, keyboard-first writing application for the
screen and keyboard you already own. It brings the focused experience of a
dedicated writer's deck to tablets, phones, and computers without requiring
specialized writing hardware.

It is designed for capturing ideas, developing independent pieces of writing,
arranging those pieces into a manuscript, and reading the continuous result.
The writing surface is intentionally quiet, with a consistent Escape menu and
contextual controls.

**Current status:** working local Python/NiceGUI prototype. The next milestone
is a standalone, offline-capable app, with Android tablets as the primary
target. See [FEATURES.md](FEATURES.md) for the roadmap and
[writer_sketchbook.md](writer_sketchbook.md) for the original design brief.

## What works today

Writing is stored as independent **chunks**. A chunk can be a sentence,
paragraph, idea, scene, note, journal entry, or another unit of the writer's
choosing. These source chunks are represented by the `Clip` data type.

Each project has source chunks and named pages. Each page has 12 positions
that reference chunks in reading order. The Page Sequence holds 100 numbered
positions that reference saved pages. Assigning, replacing, or clearing a
position leaves the source material intact. References can be repeated, and
edits to a source chunk are reflected throughout the compiled manuscript.
This provides up to 1,200 chunk placements per manuscript.

The current workflow is:

```text
Project → Write / Library → Pages → Sequence → Page Sequence → Draft View → Export
```

### Project

- Create, open, save, and close named local projects.
- Browse saved projects using the keyboard.
- Opening a saved project goes directly to its Library.
- Export the assembled manuscript as plain text.

### Write

- Create, edit, rename, save, and close individual chunks. Blank titles receive
  an indexed Untitled name, including recovery of interrupted title entry.
- Use a plain-text editor with native browser typing, selection, cut, copy,
  paste, and undo. Up/Down follows the focus display's visual rows.
- Changes are saved automatically after a short pause in typing and when the
  editor loses focus. An explicit Save action is also available.
- The bottom bar offers New Chunk, Save, Rename, and Close while writing, or
  New Chunk and Open from Library when no chunk is active.
- A secondary focus display mirrors the writing line and caret, with adjustable
  zoom, visible rows, and panel intensity.

### Library

- Browse a project's source chunks with a text preview and word count.
- Up/Down selects chunks and updates the preview while retaining focus.
- Enter opens the highlighted chunk in Write, ready for editing.
- New Chunk, Open, and Delete are available in the bottom bar. Deleting a
  source chunk requires confirmation and removes its sequence references.

### Sequence

- Arrange source chunks in the selected page's fixed 12-position, title-only
  grid. The reading order runs left to right and top to bottom.
- Assign a chunk from the Project Chunks list. Assigning to an occupied
  position replaces that placement. Empty positions are valid.
- Clear a position without deleting its source, or open an assigned chunk
  for editing.
- Save Page and Name Page are available in the bottom bar. Assignments also
  save automatically as the page is assembled.
- Navigate between numbered positions and the Project Chunks list with the
  keyboard. Browsing candidates leaves the sequence intact until Enter
  confirms the assignment.

### Pages

- Create, name, rename, and select saved pages, independently of the source
  chunk library.
- Delete an unwanted page with confirmation. Its page-sequence references
  are removed while its source chunks remain in Library.
- Open a page in the existing 12-step Sequence editor. Newly created pages
  can be edited immediately and are assigned to the manuscript separately.

### Page Sequence

- Arrange saved pages in a numbered list from 001 to 100, using the same
  assignment workflow as the chunk sequencer.
- Assign or replace a page reference, clear a position without deleting the
  page, or open an assigned page in the Sequence editor.
- Empty positions are ignored during compilation. Repeated page references
  are supported.

### Sequence View and Draft View

- Sequence View presents the assembled pages and their chunks in order, with
  numbered page headings and chunk boundaries.
- Draft View presents the continuous plain-text manuscript without section
  headings.
- Both views support keyboard scrolling, word counts, and TXT export.
- Compiled text is derived from the current sequence, with a blank line between
  nonempty chunks. It remains a view of the source material.

### Preferences

- Separate writing and interface fonts and font sizes.
- Background, simulated backlight color and intensity, and toolbar color and
  intensity.
- Focus display zoom (1–2.5×), one to four visible rows, panel intensity, and
  estimated character capacity.
- Named appearance themes, live preview, and restore defaults.
- Preferences and themes are persisted locally.

## Keyboard controls

The Escape menu provides screen navigation and a Back action. Context-specific
commands live on their respective screens. Tab also reaches standard controls
throughout the application.

| Where | Keys | Action |
| --- | --- | --- |
| Most screens | Esc | Open or close the master menu |
| Master menu | ↑ / ↓, Home / End, Tab | Navigate enabled menu items |
| Master menu | Enter | Open the selected workspace |
| Master menu | ← / Backspace | Return to the previous workspace, or close the menu when there is no history |
| Project menu and saved projects | ↑ / ↓, Home / End, Enter | Browse commands or projects, then activate the selection |
| Project submenus | ← / Backspace | Return from the submenu while navigating buttons |
| Write title field | Enter | Finish naming the chunk and start writing |
| Write body | Typing and editing keys | Edit the active chunk |
| Library | ↑ / ↓ | Select chunks and update the preview |
| Library | Enter | Open the focused chunk in Write |
| Pages | ↑ / ↓, Enter | Select saved pages and open the focused page in Sequence |
| Pages bottom bar | Tab, Enter | Create, open, rename, or delete a page |
| Sequence grid | Tab, arrow keys | Navigate numbered positions |
| Sequence grid | Enter | Select the position and move focus to Project Chunks |
| Project Chunks list | ↑ / ↓ | Highlight candidates |
| Project Chunks list | Enter | Assign the highlighted chunk and return focus to the grid |
| Project Chunks list | Esc | Return to the grid without assigning |
| Page Sequence | ↑ / ↓, Tab, Home / End, Page Up / Page Down | Navigate the 100 numbered positions |
| Page Sequence | Enter | Select a position and move focus to Saved Pages |
| Saved Pages list | ↑ / ↓, Enter | Choose and assign a page, then return to the position list |
| Saved Pages list | Esc | Return to the position without assigning |
| Sequence View / Draft View | ↑ / ↓ | Scroll one line |
| Sequence View / Draft View | Page Up / Page Down | Scroll approximately one reading screen |
| Sequence View / Draft View | Home / End | Jump to the beginning or end |

Opening and closing the master menu on the same screen restores the editor's
cursor, selection, and scroll position, or the reading view's focus and scroll
position. Mouse and touch controls are also available.

### Example keyboard workflow

1. Press Esc and select Project. Create a project or open an existing one.
2. Choose Library, use the bottom-bar New Chunk action, name the chunk, and
   press Enter to write.
3. Return to Library to browse the saved chunks. Press Enter on one to edit it.
4. Open Pages and create or choose a saved page. In Sequence, select a position,
   press Enter, choose a source chunk with Up/Down, and press Enter again to
   assign it.
5. Open Page Sequence and assign saved pages to the numbered list in manuscript
   order. A new or migrated project begins with Page 1 at position 001.
6. Open Sequence View or Draft View to review the compiled result. Export the
   manuscript when ready.

## Local storage and current limits

Projects, chunks, pages, both levels of sequence positions, preferences, and
themes survive application-server restarts. The prototype stores its data on the computer
running the Python server, in the Git-ignored `data/` directory:

```text
data/
  projects/<project-folder>/
    project.json
    project.db
  preferences.json
  themes.json
```

Each project's SQLite database is the authoritative source for chunk text,
pages, and sequence positions. The Library's `.txt` labels represent chunks
in that database. TXT export downloads the compiled manuscript through the browser.
Portable full-project import/export is planned.

The prototype requires a running server. A tablet can connect over the local
network without internet access, but currently depends on that host for the
application and data. The app starts with no project or chunk open. Automatic
session restoration is planned. Existing projects automatically migrate their
original sequence to Page 1 in manuscript position 001 when opened. The source
chunks, placement IDs, gaps, and compiled text are preserved.
The original sequence table is retained for migration recovery. New changes
use the page tables, so keep a backup of the original database before testing
the upgrade if you intend to return to an older version.

The core experience requires no account, subscription, or cloud service.
The long-term goal is device-local operation with dependable backup and
recovery. See [FEATURES.md](FEATURES.md) for the remaining work.

## Devices and appearance

The primary reference setup is a Samsung Galaxy Tab S7 FE in landscape with a
Bluetooth keyboard. Responsive layouts also support testing on smaller
tablets, phones, and computer browsers. The writer can customize the writing
surface and focus display to suit their screen and preferred typography.

Device and orientation styling lives in
[writer_sketchbook/static/app.css](writer_sketchbook/static/app.css).
System keyboard dictation can be used where the operating system and browser
support it. Platform-specific input, rotation, and accessibility testing remain
part of the standalone app milestone.

## Running the prototype

Requires Python 3.11 or newer. From PowerShell in the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Open `http://localhost:8081` on the development computer. A phone or tablet on
the same local network can open the server using the computer's local IP
address and port `8081`. Use a trusted local network when testing.

Automatic code reload is disabled. After changing Python or CSS, stop the
server, restart it, and reload the browser.

## Testing

Run the unit tests from the repository root:

```powershell
python -m unittest discover -s tests -v
```

The current suite contains 24 tests covering project folders, chunk
persistence, title recovery, page and manuscript references, migration of the
original sequence, compilation, and appearance/theme persistence. Browser-level
keyboard workflows have also been exercised during development. A manual smoke test should cover creating and
editing chunks, Escape navigation, opening projects, assigning sequence
positions, reading both compiled views, restarting, and exporting the
manuscript.

## Next milestone

Tablet and Bluetooth keyboard validation, followed by a feature freeze and
the native Kotlin Android app handoff. The priority is preserving the working
interface and composition model while making writing independent of the development computer. Detailed
milestones and optional enhancements are tracked in [FEATURES.md](FEATURES.md).
