"""Where each photoshop-mcp tool lives in this CorelDRAW server.

CorelDRAW is a vector editor, so a Photoshop "layer" usually corresponds to a
CorelDRAW shape, an artboard to a page, a layer/clipping mask to a PowerClip
and a pixel selection to an object selection or an offset contour.

Each entry is ``(status, targets, note)``:

* ``full``        the same outcome is available
* ``partial``     the closest CorelDRAW equivalent; read the note
* ``unsupported`` CorelDRAW's automation API has no equivalent

``targets`` name operations for ``apply_operations`` (``group.verb``) or
top-level tools of this server.
"""

from __future__ import annotations

from typing import Any

_NO_AI = "CorelDRAW's automation API has no generative or AI imaging. Do it in Photoshop, then bring the result in with image.place."
_NO_PIXELS = "Pixel-level retouching is not available in CorelDRAW's automation API. Edit in Photoshop, then use image.place or bitmap.replace."
_RECORDED = (
    "CorelDRAW runs bitmap effects from a recorded command string: record the effect once with the macro "
    "recorder, then pass the two ApplyBitmapEffect arguments to bitmap.apply_effect."
)

PARITY: dict[str, tuple[str, tuple[str, ...], str]] = {
    # Connection and info
    "photoshop_ping": ("full", ("corel_status",), ""),
    "photoshop_get_version": ("full", ("corel_status",), "The version is part of the status result."),
    "photoshop_get_capabilities": ("full", ("get_capabilities",), ""),
    "photoshop_get_state": ("full", ("corel_status", "inspect_document", "get_selection"), ""),
    "photoshop_submit_feedback": ("unsupported", (), "Product-feedback telemetry of photoshop-mcp; intentionally not ported."),
    # Documents
    "photoshop_create_document": ("full", ("create_new_document",), "Sizes are millimetres."),
    "photoshop_open_image": ("full", ("open_document",), ""),
    "photoshop_get_document_info": ("full", ("inspect_document",), ""),
    "photoshop_list_documents": ("full", ("list_open_documents",), ""),
    "photoshop_set_active_document": ("full", ("attach_open_document",), "Every edit is bound to a session, so there is no tab to keep in sync."),
    "photoshop_save_document": ("full", ("save_current_document", "save_document_as", "export_document"), ""),
    "photoshop_close_document": ("full", ("close_document",), ""),
    "photoshop_get_preview": ("full", ("render_preview",), ""),
    "photoshop_export_as": ("full", ("export_document",), "pdf, svg, dxf, png and jpeg."),
    "photoshop_resize_image": ("partial", ("page.set_size", "bitmap.resample", "shape.scale"), "Resize the page, a bitmap's pixels, or scale shapes."),
    "photoshop_crop_document": ("full", ("page.crop",), "Vector content outside the region is kept, not deleted."),
    # Artboards = pages
    "photoshop_list_artboards": ("full", ("inspect_document",), "See page_list in the result."),
    "photoshop_create_artboard": ("full", ("page.append",), ""),
    "photoshop_set_active_artboard": ("full", ("page.activate",), ""),
    "photoshop_export_artboards": ("full", ("export_pages",), ""),
    # Layers = shapes (and CorelDRAW layers)
    "photoshop_get_layers": ("full", ("inspect_document",), "Shapes and layers are both listed."),
    "photoshop_create_layer": ("full", ("layer.create",), ""),
    "photoshop_delete_layer": ("full", ("shape.delete", "layer.delete"), ""),
    "photoshop_rename_layer": ("full", ("shape.rename", "layer.rename"), ""),
    "photoshop_duplicate_layer": ("full", ("shape.duplicate",), ""),
    "photoshop_select_layer_by_name": ("full", ("select_shapes",), "Operations address shapes by id or name directly."),
    "photoshop_fill_layer": ("full", ("fill.set",), ""),
    "photoshop_fill_gradient": ("full", ("fill.gradient",), ""),
    "photoshop_set_layer_opacity": ("full", ("shape.set_opacity",), ""),
    "photoshop_set_layer_blend_mode": ("full", ("shape.set_blend_mode",), ""),
    "photoshop_set_layer_visibility": ("full", ("shape.set_visible", "layer.set"), ""),
    "photoshop_set_layer_locked": ("full", ("shape.set_locked", "layer.set"), ""),
    "photoshop_rasterize_layer": ("full", ("shape.convert_to_bitmap",), ""),
    "photoshop_merge_visible_layers": ("partial", ("shape.group", "shape.convert_to_bitmap"), "Group the shapes, then rasterize the group."),
    "photoshop_flatten_image": ("partial", ("shape.group", "shape.convert_to_bitmap"), "Group everything, then rasterize the group."),
    # Layer ordering
    "photoshop_move_layer_to_top": ("full", ("shape.order",), "action=front"),
    "photoshop_move_layer_to_bottom": ("full", ("shape.order",), "action=back"),
    "photoshop_move_layer_up": ("full", ("shape.order",), "action=forward"),
    "photoshop_move_layer_down": ("full", ("shape.order",), "action=backward"),
    "photoshop_move_layer_to_position": ("full", ("shape.order",), "action=above|below with a reference shape."),
    # Layer transforms
    "photoshop_move_layer": ("full", ("shape.move_by", "shape.move"), ""),
    "photoshop_scale_layer": ("full", ("shape.scale",), ""),
    "photoshop_rotate_layer": ("full", ("shape.rotate",), "CorelDRAW angles are counter-clockwise; pass a negative angle for clockwise."),
    "photoshop_fit_layer_to_document": ("full", ("shape.fit_to_page",), ""),
    "photoshop_place_image": ("full", ("image.place",), ""),
    # Text
    "photoshop_create_text_layer": ("full", ("text.create_artistic", "text.create_frame"), "Point text and paragraph text."),
    "photoshop_update_text_content": ("full", ("text.set_content", "text.replace"), ""),
    "photoshop_set_text_font": ("full", ("text.set_style",), ""),
    "photoshop_set_text_color": ("full", ("text.set_style",), ""),
    "photoshop_set_text_alignment": ("full", ("text.set_style",), ""),
    "photoshop_set_text_style": ("full", ("text.set_style",), "tracking is a percentage of the space character; line_spacing a percentage of the character height."),
    "photoshop_set_text_ranges": ("full", ("text.set_ranges",), ""),
    "photoshop_list_fonts": ("full", ("list_fonts",), ""),
    "photoshop_install_font": ("full", ("install_font",), ""),
    # Selections and masks
    "photoshop_get_selection_bounds": ("full", ("get_selection",), "Returns the selected objects and their bounds."),
    "photoshop_select_all": ("full", ("select_shapes",), "mode=all"),
    "photoshop_deselect": ("full", ("select_shapes",), "mode=clear"),
    "photoshop_invert_selection": ("full", ("select_shapes",), "mode=invert"),
    "photoshop_select_rectangle": ("partial", ("shape.create_rectangle", "powerclip.place"), "There are no pixel selections; draw the region and use it as a PowerClip container."),
    "photoshop_select_ellipse": ("partial", ("shape.create_ellipse", "powerclip.place"), "There are no pixel selections; draw the region and use it as a PowerClip container."),
    "photoshop_expand_selection": ("partial", ("effect.contour",), "direction=outside grows a silhouette by an exact distance."),
    "photoshop_contract_selection": ("partial", ("effect.contour",), "direction=inside shrinks a silhouette by an exact distance."),
    "photoshop_feather_selection": ("unsupported", (), "Vector objects have no feathered selection; shadows and glows take a feather value."),
    "photoshop_save_selection": ("partial", ("shape.group",), "Keep a set of objects as a named group."),
    "photoshop_select_subject": ("unsupported", (), _NO_AI),
    "photoshop_content_aware_fill": ("unsupported", (), _NO_AI),
    "photoshop_create_layer_mask": ("partial", ("powerclip.place",), "A PowerClip clips shapes to a container shape."),
    "photoshop_delete_layer_mask": ("partial", ("powerclip.extract",), ""),
    "photoshop_apply_layer_mask": ("partial", ("shape.convert_to_bitmap",), "Rasterizing a PowerClip bakes the clipping in."),
    "photoshop_apply_gradient_mask": ("full", ("transparency.gradient",), ""),
    "photoshop_create_clipping_mask": ("full", ("powerclip.place",), ""),
    "photoshop_release_clipping_mask": ("full", ("powerclip.extract",), ""),
    # Layer styles
    "photoshop_apply_layer_style": (
        "partial",
        ("effect.drop_shadow", "effect.outer_glow", "effect.inner_shadow", "outline.set"),
        "drop_shadow, outer_glow and stroke are covered; bevel_emboss has no automation equivalent.",
    ),
    # Colour adjustments
    "photoshop_adjust_brightness_contrast": ("full", ("adjust.brightness_contrast",), ""),
    "photoshop_adjust_hue_saturation": ("full", ("adjust.hue_saturation",), ""),
    "photoshop_desaturate": ("full", ("adjust.desaturate",), ""),
    "photoshop_invert": ("full", ("adjust.invert",), ""),
    "photoshop_adjust_vibrance": ("partial", ("adjust.hue_saturation",), "Saturation only; there is no vibrance control."),
    "photoshop_adjust_exposure": ("partial", ("adjust.gamma", "adjust.brightness_contrast"), "Gamma and brightness instead of exposure stops."),
    "photoshop_adjust_curves": ("partial", ("adjust.gamma", "adjust.brightness_contrast"), "No curve editor; use gamma and contrast."),
    "photoshop_apply_photo_filter": ("partial", ("adjust.color_balance",), "Warm or cool with colour balance."),
    "photoshop_auto_levels": ("unsupported", (), "No automatic tone adjustment in the automation API."),
    "photoshop_auto_contrast": ("unsupported", (), "No automatic tone adjustment in the automation API."),
    "photoshop_apply_lut": ("unsupported", (), "CorelDRAW has no colour-lookup (LUT) adjustment."),
    "photoshop_apply_gradient_map": ("unsupported", (), "CorelDRAW has no gradient-map adjustment."),
    # Filters
    "photoshop_apply_gaussian_blur": ("partial", ("bitmap.apply_effect",), _RECORDED),
    "photoshop_apply_sharpen": ("partial", ("bitmap.apply_effect",), _RECORDED),
    "photoshop_apply_noise": ("partial", ("bitmap.apply_effect",), _RECORDED),
    "photoshop_apply_motion_blur": ("partial", ("bitmap.apply_effect",), _RECORDED),
    "photoshop_apply_high_pass": ("partial", ("bitmap.apply_effect",), _RECORDED),
    "photoshop_apply_smart_blur": ("partial", ("bitmap.apply_effect",), _RECORDED),
    # History and automation
    "photoshop_undo": ("full", ("undo_last_edit",), "One step is one whole apply_operations batch."),
    "photoshop_redo": ("full", ("redo_last_edit",), ""),
    "photoshop_get_history": ("unsupported", (), "CorelDRAW does not expose its undo list to automation."),
    "photoshop_play_action": ("full", ("run_macro", "list_macros"), "CorelDRAW's actions are VBA macros."),
    "photoshop_execute_script": ("full", ("execute_script",), "Off by default; start the server with COREL_ALLOW_SCRIPTS=1."),
    # Smart objects
    "photoshop_convert_to_smart_object": ("partial", ("shape.convert_to_symbol",), "A symbol is CorelDRAW's reusable, linked object."),
    "photoshop_replace_smart_object_contents": ("full", ("bitmap.replace",), ""),
    "photoshop_create_smart_object_via_copy": ("partial", ("shape.duplicate",), ""),
    "photoshop_edit_smart_object_contents": ("unsupported", (), "Symbol editing is an interactive mode in CorelDRAW."),
    # Data-driven graphics
    "photoshop_list_datasets": ("partial", ("generate_from_csv",), "dry_run=true lists the placeholders and rows."),
    "photoshop_import_datasets": ("partial", ("generate_from_csv",), "Reads the CSV directly; no XML data sets."),
    "photoshop_generate_from_datasets": ("full", ("generate_from_csv",), ""),
    # Image stacking, generative and neural
    "photoshop_image_stack": ("unsupported", (), _NO_PIXELS),
    "photoshop_generative_fill": ("unsupported", (), _NO_AI),
    "photoshop_generative_remove": ("unsupported", (), _NO_AI),
    "photoshop_generative_expand": ("unsupported", (), _NO_AI),
    "photoshop_generative_upscale": ("unsupported", (), _NO_AI),
    "photoshop_generate_image": ("unsupported", (), _NO_AI),
    "photoshop_sky_replacement": ("unsupported", (), _NO_AI),
    "photoshop_neural_filter": ("unsupported", (), _NO_AI),
    # Recipes
    "photoshop_recipe_sticker_outline": ("full", ("recipe.sticker_outline", "effect.drop_shadow"), ""),
    "photoshop_recipe_gradient_fade": ("full", ("transparency.gradient",), "Also callable as recipe.gradient_fade."),
    "photoshop_recipe_passport_photo": ("partial", ("recipe.photo_grid",), "Builds the print sheet; cropping the face is manual."),
    "photoshop_recipe_csv_to_cards": ("full", ("generate_from_csv",), ""),
    "photoshop_recipe_split_carousel": ("full", ("export_tiles",), ""),
    "photoshop_recipe_prepare_for_web": ("full", ("export_document", "export_pages"), "Export png or jpeg at the pixel size you need."),
    "photoshop_recipe_export_social_variants": ("partial", ("page.append", "export_pages"), "One page per format, then export every page."),
    "photoshop_recipe_batch_watermark": ("partial", ("recipe.watermark", "open_document", "export_document"), "Per document; loop over files yourself."),
    "photoshop_recipe_batch_mockup_replace": ("partial", ("bitmap.replace", "export_document"), "Per image; loop over files yourself."),
    "photoshop_recipe_organize_layers": ("partial", ("layer.create", "shape.move_to_layer", "shape.rename", "shape.group"), "Built from the layer operations."),
    "photoshop_recipe_apply_color_grade": ("partial", ("adjust.color_balance", "adjust.hue_saturation", "adjust.brightness_contrast"), "No LUT presets."),
    "photoshop_recipe_remove_background": ("unsupported", (), _NO_AI),
    "photoshop_recipe_remove_distraction": ("unsupported", (), _NO_AI),
    "photoshop_recipe_sky_blend": ("unsupported", (), _NO_AI),
    "photoshop_recipe_enhance_portrait": ("unsupported", (), _NO_PIXELS),
    "photoshop_recipe_dodge_burn": ("unsupported", (), _NO_PIXELS),
    "photoshop_recipe_frequency_separation": ("unsupported", (), _NO_PIXELS),
}


def parity_table(query: str = "") -> list[dict[str, Any]]:
    needle = query.strip().lower()
    rows = []
    for name, (status, targets, note) in PARITY.items():
        if needle and needle not in name and not any(needle in target for target in targets):
            continue
        row: dict[str, Any] = {"photoshop_tool": name, "status": status, "use": list(targets)}
        if note:
            row["note"] = note
        rows.append(row)
    return rows


def parity_summary() -> dict[str, int]:
    summary = {"full": 0, "partial": 0, "unsupported": 0}
    for status, _, _ in PARITY.values():
        summary[status] += 1
    return summary
