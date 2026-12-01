"""Nuke graph construction. All Nuke operations are checked at runtime."""
import traceback

from .core import clamp, validate_media_path


class BuildError(RuntimeError):
    pass


def _knob(node, name):
    try:
        return node.knob(name)
    except Exception:
        return None


def _require_knobs(node, names, description):
    absent = [name for name in names if _knob(node, name) is None]
    if absent:
        raise BuildError("{} is missing required knob(s): {}".format(description, ", ".join(absent)))


def _set(node, name, value):
    knob = _knob(node, name)
    if knob is None:
        return False
    knob.setValue(value)
    return True


def _set_rgb(knob, rgb):
    # Nuke color knobs commonly expose three indexed components. Some versions
    # accept a tuple directly; use that only if indexed assignment is unavailable.
    try:
        for index, value in enumerate(rgb):
            knob.setValue(float(value), index)
    except Exception:
        knob.setValue(tuple(float(v) for v in rgb))


def _create(nuke, class_name, label, created):
    try:
        node = nuke.createNode(class_name, inpanel=False)
    except Exception as exc:
        raise BuildError("Could not create native '{}' node: {}".format(class_name, exc))
    created.append(node)
    if node is None:
        raise BuildError("Nuke returned no node for '{}'".format(class_name))
    node.setName(nuke.uniqueName(label))
    return node


def _connect(node, input_index, source, description):
    try:
        node.setInput(input_index, source)
        if node.input(input_index) != source:
            raise BuildError("Nuke did not retain the {} connection.".format(description))
    except BuildError:
        raise
    except Exception as exc:
        raise BuildError("Could not connect {}: {}".format(description, exc))


def _keylight_screen_color(keylight, rgb):
    knob = _knob(keylight, "screenColour")
    if knob is None:
        raise BuildError("Keylight has no 'screenColour' knob; this Nuke installation is incompatible.")
    _set_rgb(knob, rgb)


def _set_if_present(node, knob_name, value):
    knob = _knob(node, knob_name)
    if knob is None:
        return False
    try:
        knob.setValue(value)
        return True
    except Exception:
        return False


def build_composite(nuke, foreground_path, background_path, settings):
    """Create and validate an editable native-node composite; rollback only our nodes."""
    for path, role in ((foreground_path, "Foreground"), (background_path, "Background")):
        problem = validate_media_path(path)
        if problem:
            raise BuildError("{}: {}".format(role, problem))

    required = ("Read", "Keylight", "Erode", "Blur", "Premult", "Grade", "Merge2", "Viewer")
    missing = [name for name in required if not hasattr(nuke.nodes, name)]
    if missing:
        raise BuildError("Required native node class(es) unavailable: {}".format(", ".join(missing)))

    created = []
    try:
        fg = _create(nuke, "Read", "ACP_Foreground_Read", created)
        _require_knobs(fg, ("file",), "Foreground Read")
        _set(fg, "file", foreground_path)
        bg = _create(nuke, "Read", "ACP_Background_Read", created)
        _require_knobs(bg, ("file",), "Background Read")
        _set(bg, "file", background_path)

        # Force Nuke to evaluate the readers before building the rest of the graph.
        for read, role in ((fg, "foreground"), (bg, "background")):
            try:
                if read.error():
                    raise BuildError("Nuke could not read the {} footage: {}".format(role, read.error()))
            except BuildError:
                raise
            except Exception:
                # Some Nuke builds expose errors only through the node's error knob.
                err = _knob(read, "error")
                if err is not None:
                    try:
                        message = err.value()
                        if message:
                            raise BuildError("Nuke could not read the {} footage: {}".format(role, message))
                    except BuildError:
                        raise
                    except Exception:
                        pass

        key = _create(nuke, "Keylight", "ACP_Keylight_Green_Key", created)
        _require_knobs(key, ("screenColour",), "Keylight")
        _connect(key, 0, fg, "foreground into Keylight")
        _keylight_screen_color(key, settings["screen_color"])
        _set_if_present(key, "clipBlack", clamp(settings["clip_black"], 0.0, 1.0))
        _set_if_present(key, "clipWhite", clamp(settings["clip_white"], 0.0, 1.0))

        # Keylight's native despill stage is real processing. Only knobs confirmed
        # to exist on this installed Keylight are touched; no fake Grade despill.
        spill = clamp(settings["despill"], 0.0, 1.0)
        if not (_set_if_present(key, "despillAmount", spill) or
                _set_if_present(key, "despill", spill)):
            # Keylight presets and knob naming vary by plugin build. The built-in
            # Keylight despill remains available at its default setting.
            pass
        _set_if_present(key, "label", "Keylight — green screen extraction + native despill")

        erode = _create(nuke, "Erode", "ACP_Matte_Choke", created)
        _require_knobs(erode, ("size",), "Erode")
        _connect(erode, 0, key, "Keylight into matte choke")
        _set_if_present(erode, "channels", "alpha")
        _set(erode, "size", clamp(settings["choke"], -10.0, 10.0))

        blur = _create(nuke, "Blur", "ACP_Matte_Soften", created)
        _require_knobs(blur, ("size",), "Blur")
        _connect(blur, 0, erode, "matte choke into alpha softness")
        _set_if_present(blur, "channels", "alpha")
        _set(blur, "size", clamp(settings["softness"], 0.0, 10.0))

        premult = _create(nuke, "Premult", "ACP_Premult", created)
        _connect(premult, 0, blur, "refined key into Premult")

        grade = _create(nuke, "Grade", "ACP_Foreground_Exposure", created)
        _connect(grade, 0, premult, "premultiplied foreground into Grade")
        _set_if_present(grade, "channels", "rgb")
        exposure = clamp(settings["exposure"], -5.0, 5.0)
        gain = 2.0 ** exposure
        gain_knob = _knob(grade, "multiply") or _knob(grade, "gain")
        if gain_knob is not None:
            try:
                if gain_knob.arraySize() > 1:
                    for channel in range(3):
                        gain_knob.setValue(gain, channel)
                else:
                    gain_knob.setValue(gain)
            except Exception:
                # Exposure is optional if this Grade implementation differs.
                pass

        merge = _create(nuke, "Merge2", "ACP_Final_Over", created)
        _require_knobs(merge, ("operation",), "Merge2")
        _set(merge, "operation", "over")
        _connect(merge, 0, grade, "keyed foreground to Merge input 0")
        _connect(merge, 1, bg, "background to Merge input 1")
        if merge.input(0) != grade or merge.input(1) != bg:
            raise BuildError("Merge input validation failed; expected foreground on input 0 and background on input 1.")

        viewer = _create(nuke, "Viewer", "ACP_Composite_Viewer", created)
        _connect(viewer, 0, merge, "final composite into Viewer")
        if viewer.input(0) != merge:
            raise BuildError("Viewer is not connected to the final composite.")

        # A visible graph and explicit labels make the result inspectable/editable.
        try:
            key["label"].setValue("Keylight — green screen extraction + native despill")
            erode["label"].setValue("Matte choke (alpha only)")
            blur["label"].setValue("Matte softness (alpha only)")
            premult["label"].setValue("Premult refined alpha")
            merge["label"].setValue("OVER: foreground input 0 / background input 1")
            viewer["label"].setValue("AUTO COMPOSITING PRO — final composite")
        except Exception:
            pass

        return {"nodes": created, "viewer": viewer, "merge": merge,
                "keylight": key, "despill_knobs_available": any(
                    _knob(key, name) is not None for name in ("despillAmount", "despill"))}
    except Exception as exc:
        for node in reversed(created):
            try:
                nuke.delete(node)
            except Exception:
                pass
        if isinstance(exc, BuildError):
            raise
        raise BuildError("Graph construction failed: {}\n{}".format(exc, traceback.format_exc()))
