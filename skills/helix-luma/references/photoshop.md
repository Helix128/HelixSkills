# Photoshop desktop automation

Use a local UXP `.psjs` when the result must retain native PSD structure. Check the target Photoshop version against the methods used, open the source explicitly, and duplicate the document before editing. Validate the document ID, dimensions, color mode and active target. Use the documented DOM where possible and record the exact action descriptor and Photoshop version where `batchPlay` is needed. Group document changes under `core.executeAsModal`.

## PSD recipe · localized background blur

Use the source image from the [masked edit](editing.md#worked-example--protect-a-colored-product) or a flattened RGB photograph. The editable items are the source layer, the named Bézier path and the affected layer.

1. Open the source in Photoshop and duplicate it using `Document.duplicate`. Create a copy of the pixel layer to receive the effect. Keep the original layer visible below it.
2. Translate the SVG path into `PathPointInfo` anchors and incoming/outgoing handles. For the fixture's segment `M68 0 C86 22 86 58 68 80`, the top anchor is `[68, 0]` with outgoing handle `[86, 22]`. The bottom anchor is `[68, 80]` with incoming handle `[86, 58]`. Continue with the two right corners, closing the path. Store these points in a closed `SubPathInfo` and add it to the copy using `doc.pathItems.add("Background region", [subpath])`.
3. Activate the copied pixel layer. Call `PathItem.makeSelection(1, true)` and then `Layer.applyGaussianBlur(3)`. Deselect and retain the named path. This version bakes blur pixels into the copy. If the user needs the filter settings adjustable in the PSD, implement and test the specific Smart Object / Smart Filter action and its mask instead.
4. Save as a distinct PSD using the UXP file picker and `doc.saveAs.psd`. Reopen it. Toggle the edited layer to compare against the source, select the named path in Paths, and confirm that the protected region and transition are correct. Check any claimed live filter by reopening its settings in Photoshop.

Local UXP scripts run within Photoshop. If the host or permission to save the derived PSD is unavailable, deliver the local recipe and preview with PSD execution pending. Use Adobe's cloud Actions API only for an explicitly authorized cloud workflow.

[UXP scripting](https://developer.adobe.com/photoshop/uxp/scripting/) · [PathItems](https://developer.adobe.com/photoshop/uxp/2022/ps-reference/classes/pathitems) · [PathItem selection](https://developer.adobe.com/photoshop/uxp/2022/ps-reference/classes/pathitem) · [Layer filters](https://developer.adobe.com/photoshop/uxp/ps_reference/classes/layer/) · [Modal execution](https://developer.adobe.com/photoshop/uxp/2022/ps-reference/media/executeasmodal)
