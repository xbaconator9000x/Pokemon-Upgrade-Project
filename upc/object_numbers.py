"""The numbers scripts call a map's people by.

The expansion numbers the objects of a map 1, 2, 3 in the order of its list. In a hack that took somebody out of a map the others keep the number they had
(1, 3, 5), and its scripts go by those. The list stays as it is; what the numbers are goes into a table the engine reads when it loads the map."""
from __future__ import annotations

import json
import re
from pathlib import Path

TABLE = "src/data/upc_object_numbers.h"


def odd(objects: list[dict]) -> list[int] | None:
    n = [o["local_id"] for o in objects]
    return n if n != list(range(1, len(n) + 1)) else None


def apply(tree: Path, numbers: dict[str, list[int]]) -> int:
    """`numbers`: folder of the map -> number of each object, in order. Only maps where they are not 1, 2, 3."""
    tree, rows, named = Path(tree), [], {}
    for folder, ids in sorted(numbers.items()):
        f = tree / "data/maps" / folder / "map.json"
        if not f.exists():
            continue
        j = json.loads(f.read_text())
        objects = j.get("object_events") or []
        if len(objects) != len(ids) or j.get("shared_events_map"):
            continue
        rows.append((folder, j["id"], ids))
        out = []
        for i, o in enumerate(objects):
            if o.get("local_id") and ids[i] != i + 1:                      # the build would call it i + 1
                named[o["local_id"]] = ids[i]
                o = {k: v for k, v in o.items() if k != "local_id"}
            out.append(o)
        if out != objects:
            f.write_text(json.dumps({**j, "object_events": out}, indent=2, ensure_ascii=False) + "\n")
    if not rows:
        return 0
    if named:
        f = tree / "include/constants/event_objects.h"
        t = f.read_text()
        at = t.rindex("#endif")
        f.write_text(t[:at] + "// UPC: people whose number is not their place in the list of their map\n" + "".join(f"#define {n} {v}\n" for n, v in sorted(named.items())) + "\n" + t[at:])
    (tree / TABLE).write_text(
        "// Maps whose objects have other numbers than their place in the list: the scripts call them by these (upc)\n"
        + "".join(f"static const u8 sObjectNumbers_{n}[] = {{{', '.join(map(str, ids))}}};\n" for n, _, ids in rows)
        + "\nstatic const struct { u16 map; u8 count; const u8 *numbers; } sUpcObjectNumbers[] =\n{\n"
        + "".join(f"    {{{m}, ARRAY_COUNT(sObjectNumbers_{n}), sObjectNumbers_{n}}},\n" for n, m, _ in rows) + "};\n")
    f = tree / "src/overworld.c"
    t = f.read_text()
    if "upc_object_numbers.h" not in t:
        head = "void LoadObjEventTemplatesFromHeader(void)\n{\n"
        end = re.search(r"            gSaveBlock1Ptr->objectEventTemplates\[i\] = gMapHeader\.events->objectEvents\[i\];\n        \}\n    \}\n\}\n", t)
        assert head in t and end, "src/overworld.c is not as expected"
        t = t[:end.end() - 2] + "\n    for (u32 i = 0; i < gMapHeader.events->objectEventCount; i++)\n        gSaveBlock1Ptr->objectEventTemplates[i].localId = UpcObjectNumber(gSaveBlock1Ptr->location.mapGroup, gSaveBlock1Ptr->location.mapNum, i);\n}\n" + t[end.end():]
        t = t.replace(head, f'''#include "data/upc_object_numbers.h"

// The number the scripts call the map's object at this place of the list by (upc)
u32 UpcObjectNumber(u32 mapGroup, u32 mapNum, u32 index)
{{
    for (u32 i = 0; i < ARRAY_COUNT(sUpcObjectNumbers); i++)
    {{
        if (sUpcObjectNumbers[i].map == ((mapGroup << 8) | mapNum) && index < sUpcObjectNumbers[i].count)
            return sUpcObjectNumbers[i].numbers[index];
    }}
    return index + 1;
}}

{head}''', 1)
        f.write_text(t)
        h = tree / "include/overworld.h"
        s = h.read_text()
        at = s.rindex("#endif")
        h.write_text(s[:at] + "u32 UpcObjectNumber(u32 mapGroup, u32 mapNum, u32 index);\n\n" + s[at:])
        # somebody of another map, whose list is read from the ROM
        f = tree / "src/event_object_movement.c"
        t = f.read_text()
        old = "        count = mapHeader->events->objectEventCount;\n    }\n    return FindObjectEventTemplateByLocalId"
        assert t.count(old) == 1, "src/event_object_movement.c is not as expected"
        t = t.replace(old, "        count = mapHeader->events->objectEventCount;\n        for (u32 i = 0; i < count; i++)\n        {\n            if (UpcObjectNumber(mapGroup, mapNum, i) == localId)\n                return &templates[i];\n        }\n        return NULL;\n    }\n    return FindObjectEventTemplateByLocalId")
        f.write_text(t if '#include "overworld.h"' in t else t.replace('#include "global.h"\n', '#include "global.h"\n#include "overworld.h"\n', 1))
        # what lies in an item ball stands in the list as well
        f = tree / "src/item_ball.c"
        t = f.read_text()
        old = "    u32 itemBallId = (gSpecialVar_LastTalked - 1);\n"
        if t.count(old) == 1:
            t = t.replace(old, old + "\n    for (u32 i = 0; i < gMapHeader.events->objectEventCount; i++)\n    {\n        if (UpcObjectNumber(gSaveBlock1Ptr->location.mapGroup, gSaveBlock1Ptr->location.mapNum, i) == gSpecialVar_LastTalked)\n        {\n            itemBallId = i;\n            break;\n        }\n    }\n")
            f.write_text(t.replace('#include "event_data.h"\n', '#include "event_data.h"\n#include "overworld.h"\n', 1))
    return len(rows)
