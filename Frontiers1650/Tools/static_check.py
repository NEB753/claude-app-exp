#!/usr/bin/env python3
"""
Cheap structural checks for the C++ module, for machines with no Unreal Engine installed.
This is NOT a compile. It catches the mechanical mistakes that most often break UnrealHeaderTool / UBT:
  - .generated.h include missing, misnamed, or not last
  - UCLASS/USTRUCT/UINTERFACE without GENERATED_BODY
  - project-relative #includes that point at files that don't exist
  - unbalanced braces / parentheses
  - methods declared in a header with no definition in the matching .cpp (heuristic)
  - JSON validity of the .uproject
Usage: python3 Tools/static_check.py   (from the project root)
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "Source", "Frontiers1650")
errors, warnings = [], []

def rel(p): return os.path.relpath(p, ROOT)

def strip_comments_and_strings(s):
    s = re.sub(r"//[^\n]*", "", s)
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r'TEXT\("(?:\\.|[^"\\])*"\)', 'TEXT("")', s)
    s = re.sub(r'"(?:\\.|[^"\\])*"', '""', s)
    s = re.sub(r"'(?:\\.|[^'\\])'", "''", s)
    return s

files = []
for d, _, fs in os.walk(SRC):
    for f in fs:
        if f.endswith((".h", ".cpp")):
            files.append(os.path.join(d, f))

for p in sorted(files):
    raw = open(p, encoding="utf-8").read()
    code = strip_comments_and_strings(raw)
    name = os.path.splitext(os.path.basename(p))[0]

    for a, b in (("{", "}"), ("(", ")"), ("[", "]")):
        if code.count(a) != code.count(b):
            errors.append(f"{rel(p)}: unbalanced {a}{b} ({code.count(a)} vs {code.count(b)})")

    includes = re.findall(r'#include\s+"([^"]+)"', raw)
    for inc in includes:
        if inc.endswith(".generated.h"):
            continue
        local = os.path.join(SRC, inc)
        sibling = os.path.join(os.path.dirname(p), inc)
        looks_local = inc.split("/")[0] in {"Core", "Interaction", "Inventory", "Weapons", "Survival", "Construction", "World", "Save"} or inc == "Frontiers1650.h"
        if looks_local and not (os.path.exists(local) or os.path.exists(sibling)):
            errors.append(f"{rel(p)}: include not found: {inc}")

    if p.endswith(".h"):
        reflected = re.search(r"\b(UCLASS|USTRUCT|UINTERFACE|UENUM)\s*\(", code)
        gen = [i for i in includes if i.endswith(".generated.h")]
        if reflected and re.search(r"\b(UCLASS|USTRUCT|UINTERFACE)\s*\(", code):
            if gen != [f"{name}.generated.h"]:
                errors.append(f"{rel(p)}: expected exactly #include \"{name}.generated.h\", found {gen}")
            elif includes[-1] != f"{name}.generated.h":
                errors.append(f"{rel(p)}: {name}.generated.h must be the last include")
        n_types = len(re.findall(r"\b(UCLASS|USTRUCT|UINTERFACE)\s*\(", code))
        n_gen = len(re.findall(r"\bGENERATED_(?:UCLASS_)?BODY\s*\(", code))
        if n_types and n_gen < n_types:
            errors.append(f"{rel(p)}: {n_types} reflected types but {n_gen} GENERATED_BODY()")
        if "#pragma once" not in raw:
            errors.append(f"{rel(p)}: missing #pragma once")

# Declared-but-undefined heuristic: for each class in a header, look for Class::Method in any .cpp.
cpp_text = "\n".join(strip_comments_and_strings(open(p, encoding="utf-8").read()) for p in files if p.endswith(".cpp"))
for p in files:
    if not p.endswith(".h"):
        continue
    code = strip_comments_and_strings(open(p, encoding="utf-8").read())
    for m in re.finditer(r"class\s+(?:\w+_API\s+)?([AU]\w+|I\w+)\s*(?::[^{]*)?\{", code):
        cls = m.group(1)
        start = m.end(); depth = 1; i = start
        while i < len(code) and depth:
            depth += {"{": 1, "}": -1}.get(code[i], 0); i += 1
        body = code[start:i]
        # strip nested braces (inline bodies)
        flat = re.sub(r"\{[^{}]*\}", "@;", body)   # inline bodies become "@;" so they are skipped below
        flat = re.sub(r"\{[^{}]*\}", "@;", flat)
        for decl in re.finditer(r"(?:virtual\s+)?[\w:<>,\*&\s]+?\b(\w+)\s*\(([^;@]*?)\)\s*(?:const)?\s*(?:override|final)?\s*;", flat.replace("@;", "@INLINE@")):
            meth = decl.group(1)
            pre = flat[max(0, decl.start()-120):decl.start()]
            if meth in {cls, "GENERATED_BODY", "UPROPERTY", "UFUNCTION", "DECLARE_DYNAMIC_MULTICAST_DELEGATE"} or meth.startswith(("DECLARE_", "GENERATED")):
                continue
            seg = flat[decl.start():decl.end()]
            if "= 0" in seg or "PURE_VIRTUAL" in seg:
                continue
            # BlueprintImplementableEvent bodies are generated
            if re.search(r"BlueprintImplementableEvent[^)]*\)\s*$", pre.strip() + ")") or "BlueprintImplementableEvent" in pre.split("UFUNCTION")[-1]:
                continue
            if "BlueprintNativeEvent" in pre.split("UFUNCTION")[-1]:
                if f"{cls}::{meth}_Implementation" not in cpp_text and cls.startswith("I"):
                    continue  # interface events need no default implementation
                continue
            if cls.startswith("I"):
                continue
            if f"{cls}::{meth}" not in cpp_text:
                warnings.append(f"{rel(p)}: {cls}::{meth} declared but no definition found")

try:
    json.load(open(os.path.join(ROOT, "Frontiers1650.uproject")))
except Exception as e:
    errors.append(f"Frontiers1650.uproject: invalid JSON: {e}")

for w in warnings: print("WARN ", w)
for e in errors: print("ERROR", e)
print(f"\n{len(files)} files checked: {len(errors)} errors, {len(warnings)} warnings")
sys.exit(1 if errors else 0)
