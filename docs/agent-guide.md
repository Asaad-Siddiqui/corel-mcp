# Working through Corel MCP

This guide describes the Windows server. Discover the actual tool catalog first. Clients can prefix tool names. Python's compact profile has a smaller API and a different result envelope.

## Establish context

1. Call `corel_status` before document work. Check the connected build, ProgID and window handle. If the user is opening CorelDRAW, wait. Use `launch_coreldraw` only when launching is appropriate. Do not automate prompts or change machine settings.
2. Read `design_guide` with `topic="overview"`, then only the relevant topics. The same content is available through the `coreldraw-design` prompt and `corel://design/` resources. Use `workflow` for schema conventions, `direction` for original work, `reconstruction` for supplied art, `type` for fonts, `formats` for production, `pages` for a series, `revision` for existing files and `proof` before delivery.
3. Confirm exact copy, language, dimensions, page scope, output format and what must remain editable. With no visual direction, ask whether to use supplied material, research online or design from the brief alone. Never send private artwork to a third party without permission.
4. Call `get_operation_schema` with the relevant prefix. Pass actual JSON objects and arrays. Public coordinates are page-local millimetres from the top left, X right and Y down. Page numbers start at 1. The inspection value 0 means active page. The original document unit is separate.

## Select the right workflow

| Intent | Tool sequence and checks |
| --- | --- |
| New blank | `create_new_document` with `width_mm` and `height_mm`, then `inspect_document`. |
| A repeatable design | Write a local UTF-8 `.corel.json`. Supply root dimensions and either `operations` or `pages`. Validate with `validate_design` before `build_design`. Use creation operations only. |
| A long book | Start with a representative page. Set `batch_size` on build. Reuse the returned `session_id` and latest `revision` as `expected_revision` for `continue_design` until `remaining` is zero. Use `inspect_pages` in ranges. Never mix unrelated edits into a pending build. |
| Existing CDR | `list_open_documents`, then `attach_open_document` by exact path or `open_document` for a closed file. Inspect metadata, render the target page, and use `save_document_as` to a fresh copy before edits unless in-place work was requested. |
| Targeted revision | `inspect_document` with `text_only`, `offset` and `max_shapes`. Reading `page_index` does not activate a page. Activate via `page.activate` and refresh the revision. Use exact string shape IDs or unique names. |
| Reference reconstruction | Use `inspect_reference`, measure major geometry, build live text and native curves, render, align and use `compare_images`. Check editability separately. Never hide an entire supplied image behind decorative shapes. |
| Receipts or forms | `inspect_table` with one `group_id` or dedicated `layer` infers aligned rectangle positions and text centers. Check unmatched IDs, overlaps, merges and borders visually. Use `outline.set` on the rectangle or separate ruling line. Native table objects are outside this inference. |
| Proof and delivery | `render_preview` on each affected page. Check bounds, actual fonts, spelling, overflow, linked frames, legibility and printing constraints. Save or export only to the agreed location. Detach without closing user documents. |

Use `apply_operations` for edits. Its top-level arguments are `session_id`, `expected_revision`, `label` and `operations`. For clients that double-encode nested arguments use `apply_operations_file` with a local `.ops.json` array. The per-call ceiling is 500 operations and 30,000 path segments. A file design accepts up to 250 pages. Use smaller batches on slow computers.

## Change a font without rewriting the copy

Query `list_fonts` with `source="corel"` and a substring. Use the exact returned family. Windows-only proofs use `source="windows"` and `font_proof`. Obtain permission separately for searching online, downloading a specific licensed file and installing it.

Inspect the full story, linked frames and mixed formatting first. A family-only change uses one operation of this form. Replace both placeholder strings with the actual inspected values.

```json
{"op":"text.set_style","shape_id":"73","expected_text":"Current wording","font_family":"Georgia"}
```

Omit unrelated style fields. Both `text.set_style` and `text.set_content` affect the entire story. To preserve surrounding copy when replacing content, send the complete new story. Inspect the reported family, point size, exact text, line wrapping and overflow, then render again. Do not treat a bitmap, outlined lettering, a substituted face or a mixed family as verified live type.

## Recover safely

Revisions are session-specific. A stale request, missing document or timeout requires inspection. Never replay an entire batch blindly. Errors can leave partial work. The desktop server normally uses document events. Snapshot fallback is limited to 3,000 inspected objects on the active page. One-level undo and redo require a verified edit. Use one writer and retain originals.

Save As changes the working document path. Recheck it. Use `save_current_document` only for an intended in-place save. Report saved paths, changed pages, substitutions, unresolved assumptions and anything still requiring production checks.
