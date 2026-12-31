import re
import sys
import zipfile
from pathlib import Path

CASE = Path(__file__).parent
BED_CENTER = (128, 128)
COLORS = {"orange": "#FB4F14FF", "black": "#1A1A1AFF"}
OBJECTS = [
    ("base", [("base", "black")], (-50, -45)),
    ("lid", [("lid", "orange"), ("lid-text", "black")], (-50, 40)),
    ("pod", [("pod", "black")], (75, -40)),
]


def read_stl(name):
    text = (CASE / f"{name}.stl").read_text()
    index, vertices, triangles = {}, [], []
    corners = re.findall(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", text)
    for i in range(0, len(corners), 3):
        tri = []
        for corner in corners[i:i + 3]:
            if corner not in index:
                index[corner] = len(vertices)
                vertices.append(corner)
            tri.append(index[corner])
        triangles.append(tri)
    return vertices, triangles


def mesh_xml(object_id, name, color_index, vertices, triangles):
    vs = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in vertices)
    ts = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in triangles)
    return (f'<object id="{object_id}" name="{name}" type="model" pid="1" pindex="{color_index}">'
            f"<mesh><vertices>{vs}</vertices><triangles>{ts}</triangles></mesh></object>")


def model_xml():
    color_names = list(COLORS)
    resources = ['<basematerials id="1">' + "".join(
        f'<base name="{n}" displaycolor="{COLORS[n]}"/>' for n in color_names) + "</basematerials>"]
    build = []
    next_id = 2
    for name, parts, (dx, dy) in OBJECTS:
        part_ids = []
        for part, color in parts:
            vertices, triangles = read_stl(part)
            resources.append(mesh_xml(next_id, part, color_names.index(color), vertices, triangles))
            part_ids.append(next_id)
            next_id += 1
        components = "".join(f'<component objectid="{i}"/>' for i in part_ids)
        resources.append(f'<object id="{next_id}" name="{name}" type="model"><components>{components}</components></object>')
        build.append(f'<item objectid="{next_id}" transform="1 0 0 0 1 0 0 0 1 {BED_CENTER[0] + dx} {BED_CENTER[1] + dy} 0"/>')
        next_id += 1
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
            f'<resources>{"".join(resources)}</resources><build>{"".join(build)}</build></model>')


CONTENT_TYPES = ('<?xml version="1.0" encoding="UTF-8"?>'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
                 "</Types>")
RELS = ('<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        "</Relationships>")

with zipfile.ZipFile(CASE / sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", CONTENT_TYPES)
    z.writestr("_rels/.rels", RELS)
    z.writestr("3D/3dmodel.model", model_xml())
