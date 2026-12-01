"""Install the AUTO COMPOSITING PRO entry in Nuke's menu."""
import nuke


def install():
    menu = nuke.menu("Nuke")
    tools = menu.findItem("AUTO COMPOSITING PRO")
    if tools is None:
        tools = menu.addMenu("AUTO COMPOSITING PRO")
    tools.addCommand("Build Green Screen Composite...", "autocompositingpro.ui.show()")
