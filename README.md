# AUTO COMPOSITING PRO — Nuke 17

A conservative, editable green-screen graph builder for Foundry Nuke. The tool uses Nuke's installed Read, Keylight, Erode, Blur, Premult, Grade, Merge2, and Viewer nodes. It does not include third-party dependencies.

## What it builds

`Read foreground → Keylight → Erode (alpha only) → Blur (alpha only) → Premult → Grade (RGB gain) → Merge2 (over)` with the background Read explicitly connected to Merge2 input 1 and the keyed foreground connected to input 0. A Viewer node is explicitly connected to the Merge2 output. The code checks required node classes and knobs at runtime, validates connections, and removes only nodes created during a failed build.

Keylight performs the chroma extraction and its native despill processing. The UI offers a green default screen color, Keylight clip controls, alpha choke/softness, and a manual foreground exposure adjustment. Despill-amount control is applied only if the installed Keylight exposes `despillAmount` or `despill`; otherwise its native default is retained with a warning. There is no automatic color-temperature or color-match claim. The screen picker chooses a color; it does not sample a pixel from the footage. The user must inspect and tune the resulting key.

## Installation (Windows 11)

1. Copy `init.py`, `nuke_menu.py`, and the `autocompositingpro` directory into a folder, for example `%USERPROFILE%\\.nuke\\AUTO_COMPOSITING_PRO`.
2. Add that folder to `NUKE_PATH` in the environment used to launch Nuke 17, or copy the files directly into `%USERPROFILE%\\.nuke`. `init.py` is executed from a path on Nuke's plugin search path.
3. Start Nuke 17 and choose **AUTO COMPOSITING PRO → Build Green Screen Composite...**.
4. Select foreground/background files, tune controls, and build. Inspect the generated Viewer node and composite at full resolution before using it.

If the installed Nuke uses a different bundled Qt binding, the UI tries PySide6 first and PySide2 second. Nuke's actual bundled version is not presumed here.

## Limitations and safety

- This repository was developed without access to a Nuke 17/Windows runtime. No Nuke integration, codec, Keylight knob, image-quality, rendering, or GUI test has been executed. Native node class/knob availability is checked against the running installation, but runtime checks are not a substitute for testing in the target application.
- Nuke's Read node and codecs determine actual footage/container support. The extension preflight is advisory, not a codec certification. Image sequences, frame ranges, colorspace management, and footage interpretation may need manual setup in Nuke.
- Viewer node creation and connection are validated, but the code does not invoke undocumented viewer activation APIs; select/open the generated Viewer in Nuke to inspect.
- Automatic matte quality cannot be guaranteed from a single screen color. Lighting variation, motion blur, hair, transparency, and spill require shot-specific tuning. The UI does not currently implement garbage mattes or a separate edge-detail extraction branch.
- Rendering, output codec configuration, and project saving are not implemented. This avoids implying that an extension such as `.mp4` configures a valid encoder.
- The current `Grade` exposure is a simple manual RGB gain; it is not background analysis or automatic color matching.

## Diagnostics and troubleshooting

- **Missing node class/knob:** Confirm Keylight is installed/licensed and check the exact node/knob names in the Nuke 17 node panel. The build aborts and rolls back only its own nodes when a required item is unavailable.
- **Read errors / unsupported media:** Open each source in a standalone Nuke Read node and confirm the file can be decoded. Transcode to an image sequence or a supported mezzanine format if needed.
- **Poor matte:** Use the screen-color picker and Keylight clip controls conservatively. Inspect alpha in the Viewer, then adjust choke/softness; avoid aggressive erosion or blur that removes hair and motion blur.
- **Green spill:** Keylight's built-in despill is used. If the installed Keylight exposes no recognized despill amount knob, tune its native controls manually in the created node.
- **Wrong timing/format:** Configure frame ranges, retiming, pixel aspect, colorspace, and plate alignment manually; this initial version does not infer a production color pipeline.
- **Failure:** The dialog shows a useful error and writes the full Python traceback to the Nuke Script Editor. Existing nodes are not globally deleted.

## Tests

Run pure-Python helper tests outside Nuke:

```powershell
python -m unittest discover -s tests -v
```

These verify only path diagnostics and numeric clamping. The report is intentionally explicit: no Nuke 17 or Windows 11 runtime was available to execute integration tests.
