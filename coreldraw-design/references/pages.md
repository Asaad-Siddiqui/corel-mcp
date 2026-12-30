# Books, multiple pages and records

Start with a page map. Identify finished size, binding direction, recto/verso, cover versus interior, source sequence, page labels, repeated matter and exceptions. Preserve intentional blanks. Keep reading order unless the printer supplied an imposition plan. Confirm page count, spine and wrap with the binder. Do not guess thickness.

Use the same trim and a consistent baseline system. Mirror inner/outer margins for facing pages with binding allowance. For body text try 45–75 characters per line and comfortable leading for the script, then test at actual size. Plan chapter openers, running heads, folios, sections, tables, captions, cross-references, widows, orphans and long headings. For narrative copy keep paragraphs in editable frames. Flow text in complete paragraphs and check overflow, missing paragraphs, repetitions and page transitions before finalizing pagination. Never discard a tail to make it fit.

### Corel MCP page mechanics

- Create the first page once. For a short multi-page design use a .corel.json with width_mm, height_mm, and pages instead of operations. Each page has name and operations. Optional width_mm and height_mm override both dimensions for that page. Each operations array contains only layer.create, shape.create_* and text.create_* operations. Layer names may repeat on different pages. Use validate_design first.
- For a continuing job call inspect_document with include_shapes=false. Use its active_page and pages fields. Call inspect_pages for page names and dimensions in a range. Use apply_operations with page.append for page 2 onward. It activates the new page. page.rename names the active page. page.activate takes a 1-based page_index. inspect_document with page_index reads a page without making it the edit target. Explicitly activate before edits, previews or page exports. Use the newest revision after each batch. Resolve IDs on the intended page only.
- For long books, test one representative spread including the densest page. Maintain a local manifest with source range, page index, label, status and proof filename. Generate repeated elements parametrically and append in small logical batches. Save a checkpoint after verified sections. Resume by checking actual pages and existing text, never by guessing the last completed call. A book of any length need not fit a single tool request.
- Inspect every page for truncation. Verify folio sequence, TOC, references and expected page count. Export each required page deliberately. The PDF export follows document settings. Check the actual PDF range and boxes before delivery.

Example first and second side in a new file

```json
{"width_mm":90,"height_mm":54,"pages":[
  {"name":"Front","operations":[{"op":"text.create_artistic","name":"Mark","text":"Aa","font_family":"Georgia","bounds":{"x":10,"y":12,"width":18,"height":12},"fill":"#122949"}]},
  {"name":"Back","operations":[{"op":"layer.create","name":"Contact"}]}
]}
```

### Variable records

Map columns explicitly, including names with leading zeros, localized dates, currency, quantity, discount, tax basis, rounding policy and authorized serial range. Verify sample totals using decimal arithmetic. Compare row counts, duplicate or missing serials, first/last and longest values. Keep real customer records local. Do not publish or log personal data. Generate and decode codes from approved payloads. Verify a physical proof before claiming scan reliability.
