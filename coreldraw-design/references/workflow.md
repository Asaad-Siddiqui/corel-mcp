# Corel MCP workflow

Use the tool names as registered by the active client. Prefer the compact desktop catalog. The server runs locally on Windows. Do not switch to arbitrary COM scripts or change application settings to work around a missing tool.

1. corel_status once, then list_open_documents only if needed. launch_coreldraw uses the normal application launcher. If a welcome or license dialog blocks work, report it. Check prog_id, connection_method and window_handle when multiple instances are possible. A second instance can bind a different document.
2. For references use inspect_reference. For fonts use list_fonts with source=corel after connection, then font_proof for families also available in Windows. For a specific operation call get_operation_schema with prefix "shape.", "text.", "fill.", "page." or similar. A missing desktop feature means the installed build may be older. Check the returned schema before using a new option.
3. For repeatable layouts write a UTF-8 .corel.json on a local drive. Use valid JSON numbers, never NaN, shell expressions, F2 placeholders or stringified nested bounds. Validate with validate_design, then build_design once. The result is an unsaved new document with session_id and revision. For direct creation use create_new_document then apply_operations. Avoid redundant create plus build. For a long build set batch_size=50 on build_design. Call continue_design with session_id and the new expected_revision until complete is true. The file is read and validated once. Do not edit, switch pages or detach mid-build. If the connection stalls, inspect_document for remaining and revision before resuming. Pending batches live only as long as the desktop session. After a restart recover from the saved plan and actual page state. Use meaningful, unique names. Operations run from back to front on the active layer.
4. Apply edits with session_id, expected_revision, label and operations. Use the value actually returned. apply_operations_file takes the same session, revision and label plus the path to a .ops.json file containing the operations array. Use it when the client serializes nested objects as strings. Each live batch supports 1–500 operations and 30,000 path segments. Prefer much smaller batches on slow machines. A validated design can be built incrementally with apply_operations_file for large illustrations. Keep local input files below 8 MB. Split by logical group before reaching a limit. Do not split a closed contour in half.
5. Use inspect_pages for page names and dimensions. Use inspect_document with include_shapes=false for metadata, text_only=true for typography, or paginate with offset and max_shapes. render_preview returns an inline current-page PNG. Reuse an existing proof for compare_images. Never use simultaneous mutating tools on the same document.
6. save_document_as takes a fresh absolute destination_path ending in .cdr. Only use save_current_document for a named document intended to be saved in place. export_document requires format and a matching extension. Set overwrite only for an authorized target. Detach at the end. Leave the user's CorelDRAW open.

## Correct operation shapes

```json
{"width_mm":120,"height_mm":80,"operations":[
 {"op":"layer.create","name":"Mark"},
 {"op":"shape.create_path","name":"Face","path":"M 10 12 L 75 12 C 95 12 100 45 70 48 L 10 48 Z","gradient":{"start":"#0D1E49","end":"#C0DBFC","stops":[{"position":38,"color":"#477AAF"}],"angle_degrees":35}},
 {"op":"text.create_artistic","name":"Title","text":"Studio","font_family":"Georgia","bold":true,"bounds":{"x":15,"y":19,"width":40,"height":10},"fill":"#FFFFFF"}
]}
```

- Creation files allow layer.create and native shape/text creation. Put page changes, linking, grouping, clipping, imports and edits into live batches. Use actual objects for bounds and gradient. Style keys go on the text operation. Coordinates are page-local millimetres, including the path. Use explicit M L C Z commands with spaces, including a command for every segment. C takes first handle, second handle, then endpoint. Z closes the contour. Open strokes need fill "none", stroke and stroke_mm.
- Colors are #RRGGBB, [r,g,b] or [c,m,y,k] in percent. A gradient accepts start, end, intermediate stops at increasing integer positions 1–99, angle_degrees, radial, offset_x and offset_y in percent of the bounding box, and screen. Corel radial start is outer, end is center. Use shape.fade for native transparency. Test the actual highlight. A missing or incompatible advanced effect is a reason to simplify the lighting or report the limit.
- Use shape.group for editable sets, shape.combine for a compound path, shape.boolean for weld, trim or intersection, shape.powerclip for content inside container_id and shape.break_apart for subpaths. Keep the original when trying a destructive operation. Inspect IDs after restructuring. Never import an untrusted SVG.
- Use text.create_frame for body copy and text.create_artistic for short display lines. A path fit is an edit such as {"op":"text.fit_path","shape_id":"Title","path_id":"Arc"}. Use named objects or StaticID strings. Text pasted onto a screenshot is not a reconstruction.

## Recovery

On a timeout the edit may still be running. Wait for a response from corel_status, list documents, attach the exact file and inspect the current page, revision and last expected objects. Continue only with the missing work. On stale revision compare what changed, including manual edits. On restart reattach by name_or_path. On an error at operation N inspect N too, since creation may have succeeded before styling failed. Use smaller validated batches. Never retry Save As, page creation, deletion, import or a complete build blindly.
