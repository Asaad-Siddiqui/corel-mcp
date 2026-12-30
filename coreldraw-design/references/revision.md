# Revising an existing CDR

Identify the exact file with list_open_documents. When already open use attach_open_document with name_or_path set to the full path. Attach the active document only when explicitly appropriate. Otherwise open_document on a trusted local CDR, with no unrequested macro execution or dismissal of dialogs. A cloud link or a screenshot alone cannot establish which local file is safe to edit.

1. Read inspect_document with include_shapes=false and inspect_pages for the page map. Capture the starting page, file name, dirty state and revision. If the user wants a new copy, use save_document_as to a unique local .cdr before edits. Preserve unsaved work and disclose if the active version differs from disk. Never overwrite another open document. If in-place changes are explicit, retain a recoverable copy when appropriate. Do not use a blanket Save As against the original filename.
2. Identify targets by page, layer, group, shape_id and visible context. Use inspect_document with a page_index, max_shapes and offset, and text_only for copy edits. Render the relevant page for context. Same text may appear on a master, watermark, front and back. Ask if scope is unresolved. A printed label may be a paragraph, a fitted story, several curves, a bitmap or a clipped group. Inspect before choosing a method.
3. Activate the right page. text.set_content replaces the **entire story**, including linked frames. Read all of it and inspect linked_frames first. Supply expected_text with the complete original and value with the complete new story, preserving unaffected paragraphs, punctuation and line endings. If mixed formatting or other linked pages could change, protect the original and verify every affected frame. Stop and report a formatting risk if a safe targeted edit is unavailable. For outlined type rebuild the affected line as a new text object only with a matched style and permission for the replacement. Keep the source safe. For color changes preserve spot colors, transparency and gradients outside scope. For geometry modify a node or a named component before considering a whole redraw.
4. Keep invisible, locked, master and nonprinting content intact unless specifically targeted. Never drop the whole page, flatten, unlock everything or silently convert editable lettering to curves. Use shape.ungroup, shape.break_apart and shape.to_curves only with a preserved original when the change requires it. Compare before and after at matched scale, including unaffected neighbors and other pages.
5. If revision or document identity changes, inspect and reconcile. Never replay the full original batch after a partial edit or assume that Corel's last Undo belongs to the agent. Restore the starting page when appropriate. Save the requested target only. Verify the saved file and summarize the exact edits.

Example update after confirming the object and current revision

```json
[{"op":"text.set_content","shape_id":"73","expected_text":"Friday, 10 AM","value":"Saturday, 10 AM"}]
```

Use the real ID and exact client copy. After updating, inspect overflow, font substitutions and baseline alignment.
