"""
Enhanced Input assets for OpenXR (2026-11-30). Full editor. build().

Why: in neb's PCVR session the log said "No mapping context provided in the OpenXR Input project settings, action
bindings will not be visible to the OpenXR runtime". The character built its mapping context at runtime, which OpenXR
never sees (it builds its actions at session start from EnhancedInputDeveloperSettings.DefaultMappingContexts), so no
controller input reached the game: no movement, no grab, no menu.

Makes /Game/Frontiers/Input/IA_* (same names and value types as AFrontiersVRCharacter::BuildDefaultInput) and
IMC_Frontiers_Default with the Touch controller keys (sticks with a 0.15 dead zone on the action; grips, triggers,
A/B/X/Y, menu, stick click; the thumb-rest touch keys feed IA_ThumbTouch so OpenXR exposes them for the hand poses).
Config/DefaultInput.ini points DefaultMappingContexts at the IMC. The character loads these assets and adds a runtime
desktop-key context on top (WASD etc.).
"""
import unreal

EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
DIR = "/Game/Frontiers/Input"
VT = unreal.InputActionValueType

ACTIONS = [("IA_LeftStick", VT.AXIS2D), ("IA_RightStick", VT.AXIS2D), ("IA_GrabLeft", VT.BOOLEAN), ("IA_GrabRight", VT.BOOLEAN),
           ("IA_TriggerLeft", VT.BOOLEAN), ("IA_TriggerRight", VT.BOOLEAN), ("IA_PrimaryLeft", VT.BOOLEAN),
           ("IA_PrimaryRight", VT.BOOLEAN), ("IA_Sprint", VT.BOOLEAN), ("IA_BuildMode", VT.BOOLEAN), ("IA_QuickSave", VT.BOOLEAN),
           ("IA_QuickLoad", VT.BOOLEAN), ("IA_Menu", VT.BOOLEAN), ("IA_ThumbTouch", VT.BOOLEAN), ("IA_Screenshot", VT.BOOLEAN)]

KEYS = [("IA_LeftStick", "OculusTouch_Left_Thumbstick_2D"), ("IA_RightStick", "OculusTouch_Right_Thumbstick_2D"),
        ("IA_GrabLeft", "OculusTouch_Left_Grip_Axis"), ("IA_GrabRight", "OculusTouch_Right_Grip_Axis"),
        ("IA_TriggerLeft", "OculusTouch_Left_Trigger_Axis"), ("IA_TriggerRight", "OculusTouch_Right_Trigger_Axis"),
        ("IA_PrimaryLeft", "OculusTouch_Left_X_Click"), ("IA_PrimaryRight", "OculusTouch_Right_A_Click"),
        ("IA_BuildMode", "OculusTouch_Right_B_Click"),
        ("IA_Menu", "OculusTouch_Left_Menu_Click"), ("IA_Screenshot", "OculusTouch_Left_Y_Click"), ("IA_Sprint", "OculusTouch_Left_Thumbstick_Click")]
TOUCH = ["OculusTouch_Left_Thumbstick_Touch", "OculusTouch_Left_X_Touch", "OculusTouch_Left_Y_Touch",
         "OculusTouch_Right_Thumbstick_Touch", "OculusTouch_Right_A_Touch", "OculusTouch_Right_B_Touch",
         "OculusTouch_Left_Trigger_Touch", "OculusTouch_Right_Trigger_Touch"]


def log(m):
    unreal.log("[make_input_assets] " + m)


def asset(name, cls, factory):
    path = "%s/%s" % (DIR, name)
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    if not EAL.does_directory_exist(DIR):
        EAL.make_directory(DIR)
    return AT.create_asset(name, DIR, cls, factory)


def key(name):
    k = unreal.Key()
    k.set_editor_property("key_name", name)
    return k


def build():
    acts = {}
    for name, vt in ACTIONS:
        a = asset(name, unreal.InputAction, unreal.InputAction_Factory())
        a.set_editor_property("value_type", vt)
        try:   # OpenXR wants a unique localized description per action (all empty -> warnings, falls back to FName)
            a.set_editor_property("action_description", unreal.Text(name[3:]))
        except Exception as e:  # noqa: BLE001
            log("%s description not set: %s" % (name, e))
        if name in ("IA_TriggerLeft", "IA_TriggerRight", "IA_Menu"):
            try:
                a.set_editor_property("trigger_when_paused", True)
            except Exception as e:  # noqa: BLE001
                log("%s trigger_when_paused not set: %s" % (name, e))
        if vt == VT.AXIS2D:
            dz = unreal.InputModifierDeadZone()
            dz.set_editor_property("lower_threshold", 0.15)
            a.set_editor_property("modifiers", [dz])
        EAL.save_loaded_asset(a)
        acts[name] = a
    imc = asset("IMC_Frontiers_Default", unreal.InputMappingContext, unreal.InputMappingContext_Factory())
    try:
        imc.unmap_all()
    except Exception:  # noqa: BLE001
        pass
    n = 0
    for an, kn in KEYS:
        imc.map_key(acts[an], key(kn))
        n += 1
    for kn in TOUCH:
        imc.map_key(acts["IA_ThumbTouch"], key(kn))
        n += 1
    EAL.save_loaded_asset(imc)
    log("%d actions, IMC_Frontiers_Default with %d key mappings in %s" % (len(acts), n, DIR))
    return n
