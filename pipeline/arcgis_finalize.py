# -*- coding: utf-8 -*-
# ArcGIS 10.8 Python 2.7: validate all zone multipatches, create .lyr files, write index JSON.
import arcpy, os, sys, json, time
reload(sys); sys.setdefaultencoding('utf8')

proj = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
gdb_name = sys.argv[1] if len(sys.argv) > 1 else "Qionghua_ArcScene10.8.gdb"
layers_name = sys.argv[2] if len(sys.argv) > 2 else "layers"
gdb = os.path.join(proj, "arcgis", gdb_name)
layers_dir = os.path.join(proj, "arcgis", layers_name)
work = os.path.join(proj, "arcgis", "_work_zones")
if not os.path.isdir(layers_dir): os.makedirs(layers_dir)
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
    lyr = os.path.join(layers_dir, fcname + ".lyr")
    try:
        tmp = fcname + "_tmpLyr"
        arcpy.MakeFeatureLayer_management(fc, tmp)
        arcpy.SaveToLayerFile_management(tmp, lyr, "ABSOLUTE")
        arcpy.Delete_management(tmp)
    except Exception as ex:
        print("LYR ERR", fcname, ex)
    out["zones"].append({"fc": fcname, "features": n, "shapeType": unicode(desc.shapeType), "sr": unicode(desc.spatialReference.name),
        "extent": {"xmin": e.XMin, "ymin": e.YMin, "xmax": e.XMax, "ymax": e.YMax, "zmin": e.ZMin, "zmax": e.ZMax},
        "lyr": "arcgis/" + layers_name + "/" + fcname + ".lyr", "lyr_bytes": os.path.getsize(lyr) if os.path.exists(lyr) else None})
    print("CHECK", fcname, "n=", n, "type=", desc.shapeType, "extent=", (e.XMin, e.YMin, e.XMax, e.YMax, e.ZMin, e.ZMax))
with open(os.path.join(proj, "arcgis", "zones_check.json"), "w") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("DONE", len(fcs))
