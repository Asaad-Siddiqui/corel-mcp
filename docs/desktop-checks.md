# Windows verification

Run the contract suite from the README. Use a licensed CorelDRAW workstation and a fresh local output directory for live checks. Do not test in a customer's original. Record the exact major and build for each release tested.

1. With CorelDRAW closed, check registration discovery and connect a client. Confirm the desktop switch pauses calls and resumes them. Launch normally only when appropriate. With the welcome screen open, verify the original process remains and the connected version matches.
2. Use validate_design on the sample. Build the two pages once at full speed and once with batch_size 5. Continue with returned revisions. Compare page names, dimensions, root counts and PNG renderings at 800 px. Check the sun's fill stops at 0, 35, 67 and 100. Check that text_only returns the stories.
3. Bind a second independent client to the same test document. On the first, move a shape without changing the count. On the second, attempt a move with the old revision and verify rejection. Inspect again before making any more changes. Check undo, redo, unexpected expected_text, page switching, text frames, gradient transparency and file-backed operations.
4. Import a local test PNG into the sample. Confirm the shape count increased by one and undo. Confirm restored count and render. Repeat with a trusted static SVG on each supported version. Do not assume filter dialogs or transparency behavior match versions.
5. Save As to a fresh name. Reject an existing destination by default, mismatched close path and dirty close. Verify a clean saved document can close and reopen with both pages. Leave unrelated documents unchanged.
6. For each release verify paragraph reflow, older-version conversion, page geometry, color management, PDF range, export filters, PowerClip, trace and special effects on the exact target. Record unsupported features. Do not infer coverage from version discovery alone.

The preview was exercised on Windows with 24.5.0.731. This is a checklist for ongoing compatibility testing. Some features such as automated launching, legacy saves, SVG import behavior, PowerTRACE and all export filters still require independent release testing.

## Opt-in live regression

Use a ready CorelDRAW window with no drawings open. The script uses Python 3.11+ as a test driver. It creates a new A4 document through MCP, verifies a 24 pt frame at (15, 15) mm, changes Arial to Georgia, checks overflow and renders a preview. The Windows pass also checks a 2 × 2 rectangle grid and one border edit. It rejects an occupied path, saves a fresh CDR, saves a second copy and compares the original bytes. It then closes, reopens and closes only the unchanged test copy. Outputs are kept in a unique temporary directory. Stop and inspect on failure.

Run from the checkout root after building. The second command additionally needs the Python server dependencies and the intended COM connection policy in that process.

```powershell
python tests\live_windows.py --exe dist\CorelMcp.exe
python tests\live_windows.py --exe dist\CorelMcp.exe --python
```
