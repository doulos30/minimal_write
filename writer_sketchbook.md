# Writer's Sketchbook — Application Specification
**Version:** 0.1 (MVP design brief)
**Date:** December 20, 2026
**Audience:** Developer and AI coding agents working in VS Code
**Working name:** Writer's Sketchbook (provisional)

## 1. Product objective
Build a minimalist, distraction-free, offline-capable writing workspace for ergonomic tablet-and-keyboard setups. It should feel like a dedicated writing appliance, not a word processor or a general-purpose computer.

The core concept is to combine three workflows: a comfortable drafting editor, a library of independent reusable text clips, and a visual sequencer that compiles selected clips into one continuous manuscript. The sequencing model is inspired by how audio clips are arranged and rendered in a digital audio workstation. The interface and implementation should be original.

The application is intended for capturing ideas, drafting prose, organizing thoughts, journaling, and assembling rough manuscripts while away from a desktop. Final publishing and detailed formatting can happen in other software after export.

## 2. Product principles

- Free to use; no subscriptions, advertisements, or mandatory accounts.
- Local-first: writing, arranging, previewing, and exporting must work offline.
- Keyboard-first, with optional touch, mouse, and stylus interactions.
- Familiar text editing and visible, discoverable shortcuts; no command language to memorize.
- E-ink-inspired, quiet, high-contrast visual design. Actual e-ink hardware is not required.
- Avoid visual clutter, decorative animations, feature bloat, and unnecessary interruptions.
- Preserve writing immediately; never lose a draft because it has not been titled.
- Separate content from composition so rearranging a manuscript does not destructively alter the source clips.
- Landscape is the primary design target; portrait and smaller screens must remain usable.

## 3. Platform and implementation strategy
Primary test device: Samsung Galaxy Tab S7 FE (Android), using an external Bluetooth keyboard and optionally a stylus. Support Android phones through a responsive layout. Retain a feasible route to iPadOS and other browser-capable devices.

**Recommended default for the prototype:** an installable progressive web app (PWA) using Vue 3, TypeScript, and Vite. This is a proposed implementation choice, not a previously finalized requirement. Use IndexedDB for local structured storage, an offline service worker for bundled assets, and a web app manifest for installation and standalone launch. Avoid a remote application server.

Why: one codebase, straightforward Android testing, potential iPad support, and no mandatory app store fees. Prefer a static deployment over a hosted Python backend. The initial installation or software update may need internet access; daily core writing must not.

Alternative if native APK deployment becomes a hard requirement: investigate Qt 6/Qt Quick/QML with PySide6 or Kotlin/Jetpack Compose. Qt can share substantial code between platforms but needs separate device builds and additional packaging work, especially for Apple. Do not implement multiple UI stacks simultaneously. Keep domain logic and persistence interfaces separate so a later technology change is possible.

## 4. Application shell and navigation
Maintain a consistent shell across screens, with a compact top bar containing the current project name, primary tabs, and a minimal save status. Preserve each screen's state when changing tabs; rotation must not lose edits, selection, or scroll position.

Primary tabs:

1. **Write** — create and edit an individual clip.
2. **Arrange** — visual manuscript sequence editor with clip library below it.
3. **Files** — project and clip explorer, with simple folder-style organization.
4. **Preview** — assembled continuous manuscript.
Project selection and settings may be accessible from a small menu instead of additional permanent tabs. Include a discoverable keyboard-shortcuts/help view that can also be opened by keyboard.

### 4.1 Write view

- Provide a centered, paper-like text area with configurable font size, line spacing, and comfortable line length (default target approximately 80 characters, not a hard character limit).
- Show at least a substantial paragraph of surrounding context; do not impose a four-line window.
- Title field above the body; allow empty titles temporarily.
- Use standard text editing: typing, selection, Shift+arrow keys, Backspace/Delete, cut/copy/paste, and normal platform undo/redo.
- Store plain text with intentional paragraph boundaries. Do not force fixed-length lines into the underlying data.
- Auto-save on changes, before navigation, and on application backgrounding where possible. Show unobtrusive save status and an explicit error if persistence fails.
- Provide New Clip and a way back to the current project via keyboard.
- If leaving an untitled clip, display a brief naming prompt. Allow Skip/Keep automatic title so it never blocks capture or deletes work.

### 4.2 Arrange view (primary composition workspace)

- The upper area is a responsive grid of placed clip cards, comparable in concept to a DAW arrangement.
- Each card must be large enough to display a readable clip title; optional short text preview or word count only if useful.
- The grid represents ordered positions in the output, from left to right and top to bottom. It is a single ordered sequence, not audio tracks or simultaneous layers.
- The lower area is the **Clip Explorer**: a searchable list or grid of available project clips, including unused clips.
- Select a clip and insert it before/after a selected placement or append it. Support removal, moving, opening for edit, and selecting positions without requiring pointer input.
- Touch, mouse, and stylus may select and drag/reorder cards using standard pointer interaction; handwriting recognition is out of scope.
- Removing a placement closes the gap and reindexes the visual order automatically; source content remains intact.
- Permit repeated placements of a source clip if explicitly inserted. Editing that source updates each placement; removing one placement does not remove others.
- If a source clip is deleted, confirm the destructive action and explain the effect on existing placements. For the MVP, preserve referenced clips by preventing deletion until removed from the arrangement, or use a recoverable trash mechanism.
- The grid's columns and rows can change with viewport size without changing the sequence order.

### 4.3 Files view

- Create, rename, open, and remove projects.
- Browse project folders and clips in a simple file-tree/explorer interface.
- Create, rename, open, duplicate, move, and delete clips; show unused clips and titles.
- Search/filter by title and, if inexpensive, text.
- Keep organizational folders independent of manuscript order.

### 4.4 Preview view

- Display the compiled document as clean, continuously flowing text with the same readable typography.
- Always regenerate from the current ordered sequence and current clip content; the preview is derived data, not a second authoritative manuscript.
- Offer return to Arrange and a direct way to open the originating clip for edits. Do not allow edits to the generated output without a defined mapping; read-only preview is sufficient for MVP.
- Show a simple total word count if useful, and export the manuscript.

## 5. Data model and document compilation
Use stable unique identifiers internally and human-friendly automatic titles for untitled clips. Indexing and visual ordering must be independent of identity.

Suggested domain objects:

```
Project:
  id, name, createdAt, updatedAt, nextClipNumber

Folder:
  id, projectId, parentFolderId?, name

Clip:
  id, projectId, folderId?, title, body,
  autoTitleNumber, createdAt, updatedAt

Arrangement:
  id, projectId, name, placements[]

Placement:
  id, clipId, joinBefore (SPACE | PARAGRAPH | SECTION)

Preferences:
  fontSize, lineHeight, maxLineWidth,
  theme, optionalLockEnabled, lastProjectId, lastTab
```

- Assign every new clip a monotonic project-local number, e.g. "Untitled 001." Never reuse a number after deletion. User-defined titles can be changed independently of IDs.
- Store the layout as a list of placements containing clip references, not copies of text. For MVP, one arrangement per project is sufficient; the model can support multiple manuscript versions later.
- Persist the order transactionally. Do not derive order from clip creation timestamps or grid column count.
- Reorder and detach operations must be non-destructive. Clip edits immediately affect all references during preview/compilation.

### Compilation rules

1. Resolve placements in their current sequence.
2. Ignore empty or excluded placements. Preserve intentional whitespace within clip bodies.
3. Trim incidental boundary whitespace from each nonempty clip.
4. Insert exactly one chosen boundary separator between adjacent included clips: a space for continuity, a blank line for a paragraph break, or a deliberate section break. Default to a paragraph break; allow a single-space join for fragments.
5. For each retained placement after the first, apply its joinBefore setting against the previous retained clip. Never add a leading or trailing separator solely because a placement was removed.
6. Never change authored punctuation, globally collapse internal whitespace, or insert a placeholder for deleted or omitted placements.
7. Titles are organizational metadata and are not automatically inserted into the manuscript unless explicitly enabled.
8. Generate the same output deterministically for the same arrangement and clip contents.

## 6. Keyboard and input
Every common action must be achievable without a mouse, finger, or pen. Keep ordinary editing keys untouched inside text fields. Use a logical Tab order, visible focus states, arrows for grid/file navigation, Enter to open/select, and Escape to close dialogs or return focus.

Provide a discoverable, configurable shortcut reference. Proposed defaults, to validate against browser and OS conflicts:

- New clip: Ctrl/Command+Alt+N
- Search/focus the clip explorer: Ctrl/Command+K (or a non-conflicting alternative)
- Switch writing/arrangement/preview screens: visible keyboard shortcut or Tab navigation
- Reorder selected placement: shortcut with arrow keys while arrangement grid has focus
- Delete/remove placement: Delete while a placement is focused, never while editing text
- Commit dialogs: Enter; cancel: Escape
Save automatically; no Ctrl+S requirement. Do not intercept OS shortcuts or reserve key combinations necessary for everyday text editing. Keep mouse/touch targets sufficiently large and pointer support optional.

Phone dictation: users should be able to dictate into a clip through the system keyboard's microphone. An explicit record-and-transcribe button can be added after browser/platform support, permission handling, and offline behavior are verified. Do not promise offline speech recognition where the device does not support it. Core writing must remain offline even if dictation cannot operate offline.

## 7. Visual and responsive requirements

- Original monochrome/e-ink-inspired palette: off-white writing surface, dark text, restrained borders, no ornamental imagery; optional dark theme.
- Choose a comfortable font, potentially a readable monospaced typeface, with adjustable size. Keep typography stable through rotation.
- Landscape: centered writing surface with restrained width; arrangement grid above clip explorer. Secondary panes can collapse.
- Portrait: preserve the same writing experience, stack or collapse panes naturally, and allow a notepad-like view.
- Phone: prioritize quick clip creation, editing, and dictation; arrange via compact list/grid as space permits.
- Preserve current clip, cursor/selection where feasible, scroll position, and manuscript sequence on resize or rotation. Do not stretch text across an excessively wide display.
- Support large text, visible focus, screen reader labels, and sufficient contrast.
- Standalone launch and full-screen where the platform permits. No promise to prevent users from exiting or switching applications.

## 8. Local storage, privacy, and reliability

- No sign-in, remote account, or cloud sync required.
- Keep projects, clips, arrangements, and preferences on the device. For the PWA, use versioned IndexedDB schemas and handle migration safely.
- Save new or changed clips atomically; debounce frequent writes, flush before ordinary in-app navigation, and guard against concurrent save races.
- Restore last project and selected view on reopening. Never delete content because an application restarts or an untitled reminder is dismissed.
- Request persistent browser storage when supported and show a clear warning if browser data may be cleared. Local storage is not a backup.
- Provide export/import of an entire project and an assembled manuscript. Offer an easy backup reminder without making it a distracting nag.
- Optional platform-agnostic local PIN screen for journal use: a simple keypad or keyboard input, user-controlled auto-lock, disabled by default. An interface PIN alone does not secure data at rest. If advertised as protecting private content against file or storage access, use reviewed local encryption with a properly protected key/password, authenticated encryption, and clear recovery limitations. Avoid storing plaintext PINs or promising recovery that is unavailable. Never implement custom cryptography.
- No analytics, external fonts, or remote services by default. Bundle required assets.
- If the application cannot save (quota, permission, storage error), clearly surface that and allow export/recovery of the current text.

## 9. Import and export
At minimum:

- Export compiled manuscript as UTF-8 plain text (.txt); optionally Markdown (.md).
- Export a complete portable project as a ZIP containing individual clip files and a versioned JSON manifest with clip metadata, folder hierarchy, and arrangement order. Include compiled manuscript if desired. Map display titles to safe filenames while preserving stable IDs.
- Import the same project archive and validate its contents, manifest version, and references before writing. Never overwrite an existing project by default; import as a new project or explicitly confirm replacement.
- Test round-trip export/import to ensure clip bodies, titles, paragraph formatting, and ordering survive intact.
- Do not require users to access a hidden browser-storage location manually.
- No proprietary export format is needed. DOCX, PDF, EPUB, direct cloud sync, and integrations are future optional features.

## 10. MVP delivery plan

1. Implement domain types, ordered-placement operations, and deterministic compiler with unit tests.
2. Implement local storage and migration layer. Build project/clip CRUD, automatic indexing, autosave and recovery behavior.
3. Implement persistent shell, Write tab, and Files tab with keyboard-friendly navigation.
4. Implement Arrange grid plus lower Clip Explorer, insertion/removal/reordering, and touch/pointer interaction.
5. Implement compiled Preview and TXT/project ZIP export and import.
6. Implement responsive styling, state preservation on rotation, installable/offline deployment, and Android tablet testing.
7. Add optional PIN interface and security design; do not describe it as encryption unless implemented and tested. Validate phone dictation with device keyboard.
8. Polish keyboard shortcuts, accessibility, save/error UX, and test all acceptance criteria. Test iPad/browser compatibility when hardware is available; do not block Android prototype on that.
Keep implementation modular: domain model/compiler; repository/persistence; app state and commands; view components; input/keyboard bindings; export/import; tests. Use typed interfaces, test fixtures, and minimal dependencies. No new features outside MVP without an explicit scope decision.

## 11. Acceptance criteria

- The user installs/opens the app on the Android tablet, disconnects internet, and can create, type, arrange, preview, export, close, and reopen a project.
- A clip can be created and auto-saved without its title; leaving the editor prompts for a name, skipping retains the automatically indexed name, and reopening shows the saved content.
- Given clips A, B, C arranged in that order, moving C before A produces C, A, B. Removing A yields C, B with no unintended gap; A remains available in the Clip Explorer.
- Editing a clip changes every placement referencing it and the compiled preview. Duplicating a source clip creates an independent new ID.
- Choosing a single-space join versus paragraph break gives exactly the specified boundary separators; removing an intermediate clip leaves no phantom blank lines or spaces.
- Normal text editing shortcuts and text selection work with an external keyboard. Project navigation, clip creation, arrangement editing, and preview are possible using keyboard only.
- Mouse, touch, and pen can arrange clips without changing the source text.
- Rotating landscape to portrait retains the active project, draft, and ordering while keeping the text readable.
- Full project export/import on a second supported device preserves content, metadata, hierarchy, and arrangement order.
- Storage failure is visible; drafts are never falsely marked saved.
- The optional PIN cannot be represented as encryption unless data-at-rest protection is actually implemented.
- No account, internet connection, paid service, or subscription is required for the core writing workflow.

## 12. Explicit exclusions
No custom hardware or OS; no exact imitation of a proprietary interface; no elaborate publishing suite, rich page layout, handwriting recognition, social features, collaborative editing, AI writing assistant, mandatory cloud backend, built-in web browser, or complicated command language. No desktop-specific feature development for the first release.

## 13. Instructions to the implementation agent
Start by producing a concise architecture plan, technology rationale, directory structure, schema, implementation milestones, and a test strategy. Confirm the recommended PWA path versus a native Android APK before committing the production stack. Implement the MVP in small, testable increments. Do not invent additional functionality. Prioritize local data integrity, keyboard accessibility, responsive typography, and the non-destructive clip sequencer over visual embellishment. Make a runnable prototype with sample content and documented build/run/offline-test instructions, then evaluate it on real tablet hardware.