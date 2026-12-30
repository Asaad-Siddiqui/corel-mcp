# Design and production by format

Choose the output and constraints before choosing a style. Use the printer's template for the specific product, stock and finishing process. The examples below are provisional starting points when a proof is appropriate. A different customer specification wins.

## Banners, flex, flags, signs, storefronts and exhibition panels

Decide the main read at distance. Test brand, offer and action at thumbnail size. Use a real proportion, viewing distance, lighting and contrast. Scale the proof to simulate distance. If printing at 1:10, convert dimensions, stroke widths, bleed and hardware keep-outs consistently. Include the scale on handoff. Confirm hem, pole pockets, folds, eyelets, seams, stand hardware or roll-up base. Keep lettering clear. Do not apply one universal margin or DPI to all sizes. A 3 mm bleed for a card is not a plan for a welded flex.

## Posters, flyers, invitations, certificates and social graphics

Identify the first two seconds of reading, then the information on a closer look. Work from one distinctive shape, photograph, type treatment or illustration. Use a separate detail rhythm for date, venue, eligibility, time, admission or CTA. Check day/date agreement and full address. Keep names, signatures and serials editable. A certificate needs room for the longest name. An invitation needs accurate script, family names and RSVP. For digital variants recompose for the target aspect, platform safe areas and sRGB export. Avoid cropping a landscape composition mechanically into a vertical one.

## Logos, seals, icons, monograms and apparel

Check silhouette at small size, counter openings and reproduction on light/dark grounds. Custom letterforms may use curves, but keep supporting copy live. Establish minimum line/gap with the maker for vinyl, screen print, embroidery or laser cutting. Separate inks, crease lines or cutting contours only when specified. Watch double cuts, self intersections and open paths. Do not present stock icons as original exclusive marks. Supply alternate lockups, cut files or transparent exports only when requested.

## Visiting cards, business stationery, menus and price lists

Use the supplied trim. Common proofs include 90 × 54 mm and 85 × 55 mm. Confirm regional size, front/back orientation, duplex flip, corners, bleed and safe area. Try 3 mm bleed and 4 mm inset only as provisional small-card assumptions. Test at true size. Keep contact text, country codes and address legible. Do not generate a QR pattern until the intended payload is known. Generate a real code, preserve a four-module quiet zone for a standard QR and decode the final export. With an available local QR encoder, export a matrix from the approved payload, merge continuous dark modules into runs and combine them into a compound path. Check the rendered code locally, for example with OpenCV QRCodeDetector.detectAndDecode, and compare the decoded string exactly. If it fails, increase size or contrast, restore quiet space and retest. If unavailable, leave a clearly marked blank proof area and request a verified code. Keep placeholder contact rows visibly provisional. Menus benefit from aligned numerals, repeated spacing and labels that do not depend on color alone.

## Receipts, invoices, bill books and forms

Read the pages topic. Make fields easy to scan and physically fill in. Use tabular amounts, aligned decimal places, consistent ruling, sufficient handwriting space and explicit currency. Confirm ticket width and printer imageable width for thermal receipts. Check black-only output for low-end printers. For multipart stock allow binding and perforation space, matching serials and copy labels. Never invent legal or tax terms.

For an editable grid use a dedicated layer or group with one rectangle per cell and live stories inset inside each box. inspect_table infers rows and columns from rectangle positions, then matches text centers. Check unassigned text, overlapping anchors, merged cells and the page render. For a border use outline.set with the rectangle ID, stroke and stroke_mm. A shared edge may belong to both neighbors. Use separate rule lines when individual sides need independent styling. Native table cells and grids drawn solely with lines cannot be read as rectangle grids. Preserve the source and report that limitation.

## Labels, packaging, stickers, folded leaflets and books

Obtain the actual dieline, fold order, panel widths, spine or binding specs. Keep artwork and technical lines separate. Validate seam and flap clearances, barcode size, orientation, ingredients, variable data and required statements from the customer. Test front, back and reading order with a folded proof. Do not send a die, varnish or foil layer as process ink accidentally. Confirm spot names, overprint and finish requirements with the printer. Use the pages topic for multi-page content.
