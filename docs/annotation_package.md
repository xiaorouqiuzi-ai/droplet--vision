# Annotation Package — 标注包

Implemented offline collaboration through a single `.dvapkg` file, without sharing
original Cine datasets. Annotation Package is transport for raw-frame subsets and
human annotation snapshots, **not a fourth canonical data layer**. Original
AnnotationDocument remains the human source; returning reviews are candidates.


## Creating an Annotation Package from a Cine

**Functions → Create Annotation Package from Uniform Cine Sampling…** works with a
single selected Cine, even with no open AnnotationDocument or existing annotations.
Choose the Cine, requested sample count (default 50, range 2–10000), purpose
(annotation/review/general), and optional context radius (default 0). The dialog
reads metadata in a worker and previews actual count, first/last and approximate interval.

For F = 32196 and N = 50, export produces **exactly 50 target frames**, including
frame 0, frame 32195 and 48 uniformly distributed intermediate frames:
**50 sample points = 49 intervals**, approximately 657.04 frames apart.
`uniform_frame_indices(F, N)` rounds `i * (F - 1) / (N - 1)` to the nearest integer
(ties to even), with deterministic bounds/correction and an explicit uniqueness check.
When F < N, the UI requires confirmation to export all F unique frames; Cancel exports
nothing. A one-frame Cine produces one target after this confirmation.

Every sampled point is a target. Optional context is extra, clamped and deduplicated;
it never changes the target count. This uses frame index, **not header FPS, TIME64
spacing, image-change scores or physical-event classification**. The existing
`frame_sampling_v1` anchor/change-peak Queue sampler is unchanged.

Default filename: `<cine_stem>_uniform_<N>.dvapkg`. Default output is under
`outputs/annotation_packages/exported/`. Never export inside the source Cine directory.
Frames are read lazily, encoded and pixel-checked one at a time; the container retains
compressed PNG bytes, not a decoded full video. Package safety size limits still apply.

## Annotation Package v2 and legacy compatibility

New exports use `package_kind = "annotation_package"`, `package_format_version = 2`
and `package_purpose = "annotation"`, `"review"` or `"general"`. Purpose describes the
workflow and does not restrict the editor. The annotation document schema stays unchanged.
**Zero object records and zero Frame States are legal** when raw frames are present.
The immutable base snapshot can be empty. Uniform export includes annotations from the
currently open matching Cine document if available; otherwise it creates an empty base.

Older `.dvrpkg` files remain supported, including v1 manifests with no `package_kind`.
Open accepts `.dvapkg` and `.dvrpkg` without manual migration, and preserves old review
metadata. Save As defaults to a new `_annotated.dvapkg` name; saving a legacy package
retains its validated legacy manifest. SHA-256 inventories are regenerated on every save.

Functions contains independent utilities and collaboration workflows; ordinary Cine,
AnnotationDocument and Session operations keep their existing menus. Future extraction,
dataset export, prediction import and measurement export are not implemented here.

## Annotating from zero

Open the raw-only package from **Functions → Open Annotation Package…**. No CineReader
or original dataset is needed. Use Polygon, Magic Wand, Point, labels, Frame States,
Notes, Uncertain and Rename. Save As, close and reopen to continue annotation.

### Quick Save the current package

In Annotation Package Mode, changing annotation data shows **Save Annotation Package /
保存标注包** at the bottom right of the playback/navigation bar. It is hidden for a
clean package and in normal Cine mode. Clicking it safely overwrites the currently
opened single-file `.dvapkg` without a Save As dialog. The application writes and
fsyncs a staged package beside the destination, regenerates SHA-256 checksums,
validates the package, then atomically replaces the original. Success clears the
dirty title marker and hides the button; failure preserves the original and leaves
the button visible. A read-only file prompts you to use Save As elsewhere.

**Save Annotation Package As…** remains available for a copy, returned work or a
new version. Legacy `.dvrpkg`, unpacked folders and packages without a file path
show **Save as New Annotation Package** and use Save As (default `.dvapkg`); this
first version does not overwrite legacy files or update package directories in place.
Ctrl+S retains its existing Session behavior; the new button has no shortcut.

Opening a saved package alone is clean. Dirty tracking compares effective active
objects/states, notes and explicit review decisions/progress. Undo back to the
saved work hides the button; Redo shows it again. Inactive immutable records and
audit history remain in memory and are included by any subsequent save, but
Undo-only history changes do not force a save. Zoom, pan, display mode, visibility,
language and layout do not mark the package dirty. Pending Notes are flushed before
saving. Saving does not create annotation revisions, approve Ground Truth or alter
raw PNGs, TIME64, Scheme IDs or Ref90 provenance.

The full-index timeline remains 0…F−1. Click lower available/target markers or use
Previous/Next available frame. Unpackaged frames produce a message and retain the
actual displayed frame and TIME64. The left panel reports target/done/remaining counts.
A target counts as done for this progress display if it has an active human object,
active human Frame State or an explicit “Mark frame reviewed” action. Merely viewing
it never completes it. These PENDING/DONE progress semantics are not scientific approval
or Queue status, and individual records remain unreviewed until explicitly reviewed.

Return the saved package to its sender. For a flagged empty base, a matching Cine's
new AnnotationDocument may receive new objects as Reviewed/manual candidates even if
its document UUID differs. Cine identity, file size and dimensions still must match.
For nonempty bases the original document ID and immutable base records are still required.
Returned Frame States remain history candidates, as explained below.

## For Annotator

1. Open the Cine and its AnnotationDocument. **Save Annotations** first, retaining
   that original document ID/history for the eventual merge.
2. Choose **Functions → Create Annotation Package from Current Annotations… / 从当前标注创建标注包…**.
3. Select current frame, all human-annotated frames in this Cine, or selected Queue
   statuses (defaults DONE/NEEDS_REVIEW). Queue export requires its local dataset
   root and associated saved documents; same-Cine current unsaved edits are included.
4. Set context before/after each target: default **±5**, allowed 0–100. Context
   clamps to Cine bounds and deduplicates overlapping frames. It is not a review target.
5. Optionally enter a creator alias. Save a new `.dvapkg`; default directory is
   `outputs/annotation_packages/exported/`. Export summary reports actual frames,
   objects/states and bytes. No fixed compression ratio is promised.
6. Send that file to the reviewer using your chosen transfer method. The application
   does not upload it or synchronize a server. Retain your original document and Cine.

Optional unpacked-folder export creates a new directory with the same contents;
Functions → Open Annotation Package Folder… reads it. Prefer the single file when sending,
so no PNG or checksum member is accidentally omitted. Different Scheme snapshots
must be exported separately. A custom frame checklist is not implemented.

## For Reviewer

1. Follow [Getting Started](getting_started.md) to install/launch the source checkout.
   You need the package, **not the original Cine or its folder structure**.
2. Choose **Functions → Open Annotation Package… / 打开标注包…** and enter an optional
   reviewer alias. No legal name is required. Integrity errors stop loading.
3. Confirm the title says **Annotation Package Mode / 标注包模式**. The left panel
   names the package, original Cine total and available packaged-frame count.
4. Use **Previous/Next review target** for assigned frames and **Previous/Next
   available frame** for context. Multi-Cine packages have a Cine selector.
5. Inspect Raw/Ref90, objects, State and notes. Use the existing Select/Polygon/
   Wand/Point tools to edit or add. Accept/Reject selected objects creates decisions;
   deletion in this mode records rejection rather than removing the original snapshot.
6. Edit State checkboxes/quality/notes or use Accept/Reject/Needs Review for the
   active State. Add an optional **Review note…** for the frame. Mark frame reviewed
   explicitly; opening a frame alone does not count as progress.
7. If finished, choose **Complete review** explicitly. Otherwise status remains
   `in_review`. Further edits invalidate completion. Undo/Redo retains original history.
8. **Functions → Save Annotation Package As… / 保存标注包为…** writes a new
   `_annotated.dvapkg`. Annotation Save also routes here in package mode. Return
   this new file; retain the received original.

Switching package Cine retains each document's in-memory changes but clears the
current Undo stack. Closing/switching away checks dirty work across the whole
package. Autosave under `outputs/annotation_packages/temp/` is a recovery copy, not
formal Save. Package path/dirty state are visible in Current Annotation Data.

## Returning to Annotator

1. For packages with existing base records, open the **original Cine and original
   AnnotationDocument**. For an empty-base task, open the matching Cine; a newly
   created document is allowed. Save any local work before importing as usual.
2. Choose **Functions → Import Returned Annotation Package… / 导入返回的标注包…** and select the returned `.dvapkg`.
3. If local active A is unchanged, reviewer A → B imports as Reviewed B. Manual A
   remains active and its original content is unchanged. New reviewer objects also
   enter Reviewed; rejected derivatives remain history without deleting local Manual.
4. If you changed A → C while the reviewer made A → B, the conflict dialog shows
   Base / Local / Reviewer. Explicitly choose **Keep local**, **Use reviewer as
   Reviewed candidate**, **Keep both as Reviewed candidates**, or **Defer**.
   There is no default choice and no silent overwrite.
5. Inspect the Reviewed layer and lineage, then **Save Annotations** to persist
   the merge. Original Manual remains available for comparison. Reimporting the
   same returned record does not duplicate it; ID collisions with different content fail.
6. Evaluate final acceptance separately. No returned change automatically becomes
   Ground Truth and no Queue item is automatically marked Done.

Returned Frame State candidates are retained in immutable State history and import
metadata, without replacing the local active State pointer. **A dedicated State
comparison/adoption UI is not implemented**; inspect JSON/history when evaluating
those candidates. Keep-both preserves the local State and returned candidate.
There is no automatic bulk promotion to Ground Truth.

## Available frames and timing

A package is sparse, not a complete Cine. Unavailable navigation shows a message
and retains the current image, never inventing a black frame. The full-index
slider has lighter lower ticks for available frames and orange lower triangles
for targets. Upper human annotation markers remain separate and clickable.
Playback follows available frames and is not evidence of continuous experimental time.

Raw TIME64 integers, relative timestamps and timing status are copied directly.
The reviewer must not reconstruct timing from frame index/header FPS. Preserve
unresolved mismatch even when the image looks correct.

## Raw pixels, Ref90 and Scheme snapshot

v2 exports **raw uint8 grayscale PNG**, checks pixel equality on writing and saves
SHA-256. No screenshots, enhanced previews, full Cine, absolute dataset root or
raw pixels inside annotation JSON are included. Geometry stays in raw image space.

Ref90 preset ID, reference frame/P90, target and locked gain are display provenance.
The reviewer applies the same gain to raw PNGs without reading Cine or re-estimating
per frame. Missing valid gain gives Raw fallback. Scientific grayscale remains raw.
Manual/Auto are separate display modes; Wand still consumes raw pixels.

The embedded Scheme includes Object taxonomy, State schema and display settings.
Package mode uses that snapshot rather than local palette revisions. Unsupported
semantic configurations fail explicitly, never relabeling silently. Stable IDs,
reviewer alias, package ID, application versions and `derived_from` preserve provenance.
Original merge bases are immutable; reviewer records are manual, not model predictions.

## Upgrading a partly annotated package

A standard Scheme v1.0 package can be upgraded **inside Package mode** to v1.1,
adding **折射透光 / Refracted light region** without re-exporting or losing completed
annotation work. Opening a package never upgrades it automatically.

1. Open the saved `.dvapkg` or legacy `.dvrpkg`. In the left **Annotation Scheme**
   section, inspect **Current scheme** and **Available upgrade**.
2. Click **Upgrade annotation scheme… / 升级标注方案…**. The confirmation lists
   the new class and retention guarantees. Cancel leaves the package unchanged.
   Confirm/cancel any unfinished polygon draft before upgrading.
3. Confirm v1.0 → v1.1. All seven Objects appear immediately. Existing object IDs,
   geometry, instance names, active/inactive history, Frame States, review status,
   progress and support-rod templates/offsets remain intact. The current frame
   and selection stay in place. The session Undo stack resets because commands
   refer to the old work documents; persisted annotation history is not erased.
4. **Save As** defaults to `<name>_scheme_v1_1.dvapkg`. The original input file is
   protected from overwrite in this upgrade session. Cancelling Save As leaves a
   dirty upgraded package in memory; the bottom save button continues to open Save
   As until a separate copy is saved. Save failures retain the original file and
   the in-memory work. Subsequent Quick Save updates the new copy atomically.
5. Add/edit refraction regions normally, save, close and reopen the upgraded copy.

Only the approved additive v1.0 → v1.1 transition is supported. Compatibility is
checked against full scheme definitions, not just version numbers. Existing six
label definitions, display styles and State rules are preserved; custom or
unsupported schemes are not silently replaced. Cavity candidates are never
reclassified and no Frame State is inferred from the new label. Ordinary
Apply/Modify/Open Scheme controls remain disabled in Package mode.

The upgraded container uses Annotation Package v2 and synchronizes the embedded
scheme/taxonomy/State files, working-document scheme metadata and manifest. The
original base documents and their hashes remain unchanged for three-way merge.
`manifest.scheme_migrations` records a migration ID, package ID, actor, timestamp,
application version, original scheme snapshot/hash, target scheme/hash, added IDs,
original format version, base hashes and pre-upgrade work-document hashes. Each
work document appends a matching audit entry. Existing history remains intact.
Raw PNG bytes, TIME64, frame indices, target/context inventories and Ref90 metadata
do not change. Saving regenerates checksums, validates the migration and structure,
then atomically writes the copy. Checksums protect integrity, not signer identity.

**Returning an upgraded package:** if the canonical source JSON still uses v1.0,
import stops without importing any records and displays explicit upgrade steps.
In Cine mode, load that source JSON, select v1.1 under Annotation Scheme, click
Apply, save a copy, then import the returned package again. The original document
ID/history must be retained for nonempty bases. Incompatible/custom semantics
require reconciliation. The importer never silently upgrades canonical data.
After compatibility checks, existing base/local/reviewer conflicts and Reviewed
candidate rules still apply; canonical Ground Truth and Cine-wide rod templates
are never automatically replaced. Migration provenance is retained in import history.

## Container and integrity

```text
manifest.json
scheme/annotation_scheme.json
scheme/object_taxonomy.json
scheme/frame_state_schema.json
frames/<logical-cine-id>/frame_000966.png
annotations/<logical-cine-id>.review_annotations.json
review/review_state.json
checksums/sha256.json
```

Manifest records format/package/app versions, creator, Cine identity, frame roles,
TIME64, PNG hashes, base document ID/full hash/snapshot hash/active IDs and gain.
Annotation containers hold immutable base and review documents for exported frames
plus required ancestry. No complete Prediction Store is included; necessary model
ancestors of human-reviewed records retain their provenance.

Checksums cover every payload member and detect corruption, not authentic reviewer
identity. Structural validation rejects unsafe/absolute paths, traversal, symlinks,
duplicates, unsupported images, altered base records and unexpected files. JSON
with accidental local absolute paths is rejected rather than silently disclosed.
ZIP contents are read in memory without extraction into dataset folders. Expanded
ZIP budget is 1 GiB, single member 128 MiB, at most 20,000 members: use small batches.

Saving stages a temporary container beside the destination, flushes/fsyncs and
validates it, then uses atomic replace. Failure preserves the existing destination.
Source Cine size/mtime are checked unchanged after export. Checks are not proof
against malicious edits that preserve file metadata.

## Batch Annotation Package Generation

Choose **Functions → Create Annotation Packages from Folder…** (中文：按文件夹批量创建标注包).
Select a source dataset folder and a separate output parent, set samples per Cine
(default **20**) and optional context radius (default **0**), then **Scan**.
The dialog snapshots the active Annotation Scheme for the entire batch. Scanning
recursively reads metadata, without decoding images, and previews frame counts,
relative paths, short files, existing destinations and errors. Click **Start
creating** to run the job in a worker thread; progress includes current Cine and
decoded frames, including the extra Ref90 reference read.

The source folder's own name and every relative subdirectory are retained:

```text
A/B/111.cine      → Packages/A/B/111.dvapkg
A/C/222.cine      → Packages/A/C/222.dvapkg
A/B/sub/333.cine  → Packages/A/B/sub/333.dvapkg
```

Discovery matches `.cine` case-insensitively, including Unicode/space-containing
paths. Empty directories are not copied. Filesystem links/junctions are not
followed during discovery. Select a dataset folder rather than a drive root.
Output inside the source tree, including paths redirected there by links, is
rejected. Ambiguous Cine names mapping to the same destination are reported as
failures rather than overwritten.

Each Cine produces one raw-only v2 `.dvapkg`, using the **same uniform sampler and
package writer** as single-Cine export. For F ≥ N there are exactly N unique,
ordered targets including 0 and F−1. For F < N all F frames are exported without
duplicates or per-file modal prompts; the result is `shortened_to_all_frames`.
Optional ±context frames are deduplicated and do not increase target progress.
New packages have zero objects/states and zero completed targets. Sampling is
based on frame index, never header FPS or physical event classification.

**Skip existing** is the default and enables simple resume by rerunning the job.
**Overwrite existing** explicitly permits atomic replacement; **Report conflicts
only** lists and preserves existing destinations while creating non-conflicting
packages. Source size/mtime are checked at scan and generation, including before
commit. One failed Cine does not stop the other items. Changed sources are marked
failed with `source_unchanged=false`; investigate them before retrying.

**Cancel** takes effect at the next safe checkpoint after an in-flight read or
validation operation. Uncommitted temporary containers are removed; completed
packages remain. Only one Cine is open at a time. The existing writer retains
that Cine's selected encoded PNGs in memory, not the complete Cine or whole batch;
its existing package size limits still apply. Each Cine gets its own Ref90 gain.

`<output>/<source-name>/_batch_manifest.json` is an atomic generation log, not
Ground Truth. It records the Scheme snapshot, requested/actual counts, context,
relative source/package paths, outcomes, decoded counts, elapsed time and source
checks. No absolute source root is persisted. Rerunning replaces this latest-run
manifest; previously completed packages are retained according to the chosen
policy. Failure to write the manifest is reported in the dialog and does not
remove completed packages. The completion summary offers **Open output folder**
and **View failures**. Dedicated retry-failed/checkpoint-database features are
not part of v1.

The resulting packages support offline annotation, Quick Save, collaboration and
returned-package import exactly like individually generated packages. TIME64,
Raw PNG equality, Scheme IDs and canonical merge boundaries are unchanged.

## Scope and troubleshooting

| Situation | Action |
| --- | --- |
| Corrupt/missing checksum or PNG | Obtain an intact copy; do not bypass validation |
| Document ID/base mismatch on import | Locate the actual original annotation document |
| Unknown Scheme semantics | Use compatible software/configuration; do not rename labels |
| Queue item has no document link | Save/associate that Cine's annotations before export |
| Unsupported color/uint16 input | Package export supports uint8 grayscale only |
| Reviewer needs unbundled context | Annotator exports a new package with sufficient context |

Per-frame review notes are supported; a per-annotation note UI is not. No cloud
sync, database, real-time coediting, scientific measurement or full-Cine tracking
is performed in review mode.

Related: [Editor](annotation_editor.md) · [Data Architecture](data_architecture_concept_v1.md) · [Index](README.md).


## Package-wide support-rod templates

In Package Mode the checkbox reads **应用全包 / Apply to entire package**, never
Apply to entire Cine. It appears only for `support_structure`, and is disabled
without a confirmed source or existing template. Draw rods on a clear packaged
frame; right-click one and choose **Set as support-rod template and apply to entire
package**. All confirmed editable rods on that frame form the set. Existing
template replacement is confirmed.

Each package Cine's annotation snapshot may contain this backward-compatible node:

```json
{
  "package_templates": {
    "support_structure": {
      "enabled": true,
      "source_frame_index": 32195,
      "annotation_ids": ["confirmed-source-record-id"],
      "frame_overrides": {
        "0": {"translation": {"dx": -2.4, "dy": 1.7}}
      }
    }
  }
}
```

The manifest defines the available domain, including target and context frames.
Source frames and offset keys must belong to it. Normal Cine `cine_templates`
snapshots remain separate and immutable in package mode. Neither enabling nor
moving a package template creates one polygon record per frame. A shared runtime
`SupportTemplateScope` resolves geometry for both modes.

Select a rod and drag **✥** to align the whole set on one frame. Vertex corrections
materialize local geometry with `creation_tool = package_support_template_override`
and source provenance. Deleting/rejecting corrections restores the projection.
Pure projections do not mark every target annotated. Source/override records and
explicit translations contribute to human markers and target progress.

**Quick Save** stores enabled state, sparse translations, local geometry and
immutable history; reopening needs no Cine. Older `.dvapkg`/`.dvrpkg` without this
node remain valid, with no inferred package template. Legacy materialized Cine
projections retain their prior review workflow.

Returned-package import adds `import_package_support_template_candidate` history
entries with a `reviewed_candidate`: template, source records/geometry, packaged
frame domain, offsets and package/reviewer provenance. Identical imports are
deduplicated; revised candidates are retained separately. **No canonical Cine
template is replaced or enabled automatically.** Ordinary records still use the
existing merge/conflict mechanism. A dedicated “adopt as Cine template / apply
selected frames / ignore” UI is not implemented in v1; candidates are preserved
for explicit review. A package describes a subset, not unbundled frames.
