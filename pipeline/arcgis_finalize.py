# -*- coding: utf-8 -*-
# ArcGIS 10.8 Python 2.7: validate all zone multipatches and write the index JSON.
# Deliberately does NOT create .lyr files: layers saved from ArcMap/ArcPy carry 2D symbology and do
# not enable ArcScene material textures; always Add Data the feature classes from the GDB.
import arcpy, os, sys, json
reload(sys); sys.setdefaultencoding('utf8')

proj = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
gdb_name = sys.argv[1] if len(sys.argv) > 1 else "Qionghua_ArcScene10.8.gdb"
gdb = os.path.join(proj, "arcgis", gdb_name)
arcpy.env.workspace = gdb
arcpy.env.overwriteOutput = True
fcs = sorted(arcpy.ListFeatureClasses())
out = {"gdb": gdb_name, "spatial_reference": "WGS_1984_UTM_Zone_50N (EPSG:32650, offsets 500000E / 4400000N)", "zones": []}
for fcname in fcs:
    fc = os.path.join(gdb, fcname)
    n = int(arcpy.GetCount_management(fc).getOutput(0))
    desc = arcpy.Describe(fc)
    shp = None
    with arcpy.da.SearchCursor(fc, ["SHAPE@"]) as cur:
        for g, in cur:
            shp = g; break
    e = shp.extent
    out["zones"].append({"fc": fcname, "features": n, "shapeType": unicode(desc.shapeType), "sr": unicode(desc.spatialReference.name),
        "extent": {"xmin": e.XMin, "ymin": e.YMin, "xmax": e.XMax, "ymax": e.YMax, "zmin": e.ZMin, "zmax": e.ZMax}})
    print("CHECK", fcname, "n=", n, "type=", desc.shapeType, "extent=", (e.XMin, e.YMin, e.XMax, e.YMax, e.ZMin, e.ZMax))
with open(os.path.join(proj, "arcgis", "zones_check.json"), "w") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("DONE", len(fcs))
